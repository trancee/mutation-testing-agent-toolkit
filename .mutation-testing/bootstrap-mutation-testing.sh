#!/usr/bin/env bash
set -euo pipefail

# bootstrap-mutation-testing.sh
# Installs shared toolkit assets and the native OMP and Copilot adapters.
#
# Invoke through the root command:
#   ./bootstrap.sh install <project-root> [--kmp] [--gated] [--junit4] [--robolectric] [--module :path]
#
# Shared payload lives under .mutation-testing/; client files stay native.
# The safe manager preflights managed paths before Gradle configuration changes.

PROJECT_PATH="."
IS_KMP=0
GATED=0
JUNIT4_MODE=0
ROBOLECTRIC_MODE=0
MODULE_PATH=":"
KOTLIN_VERSION_OVERRIDE=""
PRINT_SNIPPET=0
MIGRATE_LEGACY_GATE=0
# The gate is on only for an empty or case-insensitive "true" mutflow property,
# or a case-insensitive "true" mutationTest.enabled property.
GATE_PREDICATE='val mutationTestingEnabled =
    providers.gradleProperty("mutflow").map { it.isEmpty() || it.equals("true", ignoreCase = true) }
        .getOrElse(false) ||
        providers.gradleProperty("mutationTest.enabled").map { it.equals("true", ignoreCase = true) }
            .getOrElse(false)
'
# Earlier installs enabled the gate for any mutflow value, including "false".
LEGACY_GATE_PREDICATE='val mutationTestingEnabled =
    providers.gradleProperty("mutflow").isPresent ||
        providers.gradleProperty("mutationTest.enabled").map(String::toBooleanStrict).getOrElse(false)
'
if [[ $# -gt 0 && "$1" != --* ]]; then
    PROJECT_PATH="$1"
    shift
fi
while [[ $# -gt 0 ]]; do
    case "$1" in
        --kmp)
            IS_KMP=1
            ;;
        --gated)
            GATED=1
            ;;
        --jvm)
            IS_KMP=0
            ;;
        --junit4)
            JUNIT4_MODE=1
            ;;
        --robolectric)
            ROBOLECTRIC_MODE=1
            ;;
        --module)
            if [[ $# -lt 2 ]]; then
                echo "Usage: ./bootstrap.sh install [project-root] [--kmp] [--gated] [--junit4] [--robolectric] [--module :path] [--kotlin-version X] [--print-snippet]" >&2
                exit 1
            fi
            MODULE_PATH="$2"
            shift
            ;;
        --kotlin-version)
            if [[ $# -lt 2 ]]; then
                echo "Usage: ./bootstrap.sh install [project-root] [--kotlin-version X]" >&2
                exit 1
            fi
            KOTLIN_VERSION_OVERRIDE="$2"
            shift
            ;;
        --print-snippet)
            PRINT_SNIPPET=1
            ;;
        *)
            echo "Usage: ./bootstrap.sh install [project-root] [--kmp] [--gated] [--junit4] [--robolectric] [--module :path]"
            exit 1
            ;;
    esac
    shift
done
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPOSITORY_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ ! -d "$PROJECT_PATH" ]]; then
    echo "Error: project path '$PROJECT_PATH' does not exist"
    exit 1
fi
PROJECT_PATH="$(cd "$PROJECT_PATH" && pwd -P)"
if [[ "$MODULE_PATH" != ":" ]]; then
    if [[ ! "$MODULE_PATH" =~ ^(:[A-Za-z0-9_-][A-Za-z0-9_.-]*)+$ ]]; then
        echo "Error: module must be a Gradle project path such as :service or :backend:core." >&2
        exit 1
    fi
    if [[ ! -f "$PROJECT_PATH/settings.gradle.kts" && ! -f "$PROJECT_PATH/settings.gradle" ]]; then
        echo "Error: --module requires a Gradle settings file at the project root." >&2
        exit 1
    fi
    module_relative_path="${MODULE_PATH#:}"
    module_relative_path="${module_relative_path//:/\/}"
    module_candidate="$PROJECT_PATH/$module_relative_path"
    if [[ ! -d "$module_candidate" ]]; then
        echo "Error: Gradle module '$MODULE_PATH' does not map to directory '$module_candidate'." >&2
        exit 1
    fi
    module_real_path="$(cd "$module_candidate" && pwd -P)"
    case "$module_real_path/" in
        "$PROJECT_PATH/"*) ;;
        *)
            echo "Error: module '$MODULE_PATH' resolves outside the project root." >&2
            exit 1
            ;;
    esac
    MODULE_DIR="$module_real_path"
else
    MODULE_DIR="$PROJECT_PATH"
fi
if [[ "$IS_KMP" == "1" && "$JUNIT4_MODE" == "1" ]]; then
    echo "Error: --junit4 supports plain Kotlin/JVM projects; KMP JVM uses MutFlow's generated JUnit 6 adapter." >&2
    exit 1
fi
if [[ "$ROBOLECTRIC_MODE" == "1" && "$JUNIT4_MODE" != "1" ]]; then
    echo "Error: --robolectric requires --junit4 for a plain Kotlin/JVM companion module." >&2
    exit 1
fi
if [[ "$GATED" == "1" && "$IS_KMP" != "1" ]]; then
    echo "Error: --gated requires --kmp." >&2
    exit 1
fi

build_file="$MODULE_DIR/build.gradle.kts"
if [[ ! -f "$build_file" ]]; then
    echo "Error: build.gradle.kts not found for module '$MODULE_PATH' at '$MODULE_DIR'." >&2
    exit 1
fi
if [[ -L "$build_file" ]]; then
    echo "Error: refusing to modify a symlinked module build file '$build_file'." >&2
    exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: Python 3.10 or newer is required by the bootstrap command." >&2
    exit 1
fi
BUILD_EDITOR="$SCRIPT_DIR/edit-build-file.py"
# Prints the comment-free body of a build file's top-level plugins block; fails for unsupported layouts.
plugins_block_text() {
    python3 "$BUILD_EDITOR" plugins < "$1"
}
if ! module_plugins_text="$(plugins_block_text "$build_file")"; then
    echo "Error: bootstrap requires a top-level plugins block in '$build_file'; use manual setup for other layouts." >&2
    exit 1
fi
REQUIRED_KOTLIN_VERSION="2.5.0"
REQUIRED_MUTFLOW_VERSION="1.10.0"
version_catalog="$PROJECT_PATH/gradle/libs.versions.toml"

catalog_plugin_records() {
    local expected_plugin_id="$1"
    [[ -f "$version_catalog" ]] || return 0
    awk -v expected_id="$expected_plugin_id" '
        function trim(value) {
            sub(/^[[:space:]]*/, "", value)
            sub(/[[:space:]]*$/, "", value)
            return value
        }
        /^\[plugins\][[:space:]]*$/ { in_plugins = 1; next }
        /^\[/ { in_plugins = 0 }
        in_plugins {
            line = $0
            if (line ~ /^[[:space:]]*#/) next
            if (!collecting) {
                if (line !~ /^[[:space:]]*[^=]+=[[:space:]]*\{/) next
                alias = line
                sub(/^[[:space:]]*/, "", alias)
                sub(/[[:space:]]*=.*/, "", alias)
                alias = trim(alias)
                if (alias ~ /^".*"$/) {
                    sub(/^"/, "", alias)
                    sub(/"$/, "", alias)
                }
                entry = line
                collecting = 1
            } else {
                entry = entry "\n" line
            }
            if (entry ~ /}/) {
                if (index(entry, expected_id)) {
                    spec = ""
                    if (match(entry, /version[.]ref[[:space:]]*=[[:space:]]*"[^"]*"/)) {
                        spec = substr(entry, RSTART, RLENGTH)
                        sub(/^[^"]*"/, "", spec)
                        sub(/".*$/, "", spec)
                        spec = "ref:" spec
                    } else if (match(entry, /version[[:space:]]*=[[:space:]]*"[^"]*"/)) {
                        spec = substr(entry, RSTART, RLENGTH)
                        sub(/^[^"]*"/, "", spec)
                        sub(/".*$/, "", spec)
                        spec = "direct:" spec
                    }
                    print alias "|" spec
                }
                collecting = 0
                entry = ""
            }
        }
    ' "$version_catalog"
}

catalog_version_value_from_file() {
    local catalog_file="$1"
    local expected_name="$2"
    [[ -f "$catalog_file" ]] || return 1
    awk -v expected_name="$expected_name" '
        function trim(value) {
            sub(/^[[:space:]]*/, "", value)
            sub(/[[:space:]]*$/, "", value)
            return value
        }
        /^\[versions\][[:space:]]*$/ { in_versions = 1; next }
        /^\[/ { in_versions = 0; next }
        in_versions {
            line = $0
            sub(/[[:space:]]+#.*/, "", line)
            key = line
            sub(/=.*/, "", key)
            key = trim(key)
            if (key ~ /^".*"$/) {
                sub(/^"/, "", key)
                sub(/"$/, "", key)
            }
            if (key == expected_name) {
                value = line
                sub(/^[^=]*=[[:space:]]*/, "", value)
                if (match(value, /"[^"]*"/)) {
                    print substr(value, RSTART + 1, RLENGTH - 2)
                }
                exit
            }
        }
    ' "$catalog_file"
}

resolve_catalog_plugin_version() {
    local expected_plugin_id="$1"
    local records alias_name version_spec accessor escaped_accessor plugin_version version_ref
    records="$(catalog_plugin_records "$expected_plugin_id")"
    while IFS='|' read -r alias_name version_spec; do
        [[ "$alias_name" =~ ^[A-Za-z0-9_.-]+$ ]] || continue
        accessor="${alias_name//[-_]/.}"
        escaped_accessor="${accessor//./\\.}"
        if ! grep -Eq "alias[[:space:]]*\\([[:space:]]*libs\\.plugins\\.${escaped_accessor}[[:space:]]*\\)" "$build_file"; then
            continue
        fi
        case "$version_spec" in
            ref:*)
                version_ref="${version_spec#ref:}"
                plugin_version="$(catalog_version_value_from_file "$version_catalog" "$version_ref" || true)"
                ;;
            direct:*)
                plugin_version="${version_spec#direct:}"
                ;;
            *)
                plugin_version=""
                ;;
        esac
        printf '%s\n' "$plugin_version"
        return 0
    done <<< "$records"
    return 1
}

# Prints a Kotlin script without // and /* */ comments; double-quoted strings are kept intact.
strip_kotlin_comments() {
    perl -0777 -pe 's{("(?:\\.|[^"\\\n])*")|/\*.*?\*/|//[^\n]*}{defined $1 ? $1 : ""}gse' -- "$1"
}

# Prints "include<TAB>path" for includeBuild("path") and "catalog<TAB>path" for
# versionCatalogs from(files("path")) entries in a Kotlin settings file, ignoring comments.
settings_build_references() {
    local settings_file="$1"
    [[ -f "$settings_file" ]] || return 0
    strip_kotlin_comments "$settings_file" | perl -0777 -ne '
        while (/\bincludeBuild\s*\(\s*"([^"\n\t]+)"/g) { print "include\t$1\n" }
        while (/\bfrom\s*\(\s*files\s*\(\s*"([^"\n\t]+)"/g) { print "catalog\t$1\n" }
    '
}

relative_to_directory() {
    local directory="$1"
    local path="$2"
    if [[ "$path" == /* ]]; then
        printf '%s\n' "$path"
    else
        printf '%s\n' "$directory/$path"
    fi
}

# Prints "version|catalog-path" for the first included-build or settings catalog with a kotlin version.
resolve_included_build_catalogs() {
    local catalog_file value kind reference build_dir
    local build_dirs=("$PROJECT_PATH/build-logic" "$PROJECT_PATH/buildSrc")
    local root_catalogs=()
    local candidates=()
    while IFS=$'\t' read -r kind reference; do
        [[ -n "$reference" ]] || continue
        if [[ "$kind" == "include" ]]; then
            build_dirs+=("$(relative_to_directory "$PROJECT_PATH" "$reference")")
        else
            root_catalogs+=("$(relative_to_directory "$PROJECT_PATH" "$reference")")
        fi
    done < <(settings_build_references "$PROJECT_PATH/settings.gradle.kts")
    for build_dir in "${build_dirs[@]}"; do
        candidates+=("$build_dir/gradle/libs.versions.toml")
        while IFS=$'\t' read -r kind reference; do
            [[ "$kind" == "catalog" && -n "$reference" ]] || continue
            candidates+=("$(relative_to_directory "$build_dir" "$reference")")
        done < <(settings_build_references "$build_dir/settings.gradle.kts")
    done
    candidates+=(${root_catalogs[@]+"${root_catalogs[@]}"})
    for catalog_file in "${candidates[@]}"; do
        value="$(catalog_version_value_from_file "$catalog_file" kotlin || true)"
        if [[ -n "$value" ]]; then
            printf '%s|%s\n' "$value" "${catalog_file#"$PROJECT_PATH"/}"
            return 0
        fi
    done
    return 1
}

resolve_gradle_kotlin_version() {
    local gradle_command output version status=0 task_path="$MODULE_PATH:dependencyInsight"
    [[ "$MODULE_PATH" != ":" ]] || task_path=":dependencyInsight"
    if [[ -x "$PROJECT_PATH/gradlew" ]]; then
        gradle_command="$PROJECT_PATH/gradlew"
    elif command -v gradle >/dev/null 2>&1; then
        gradle_command="gradle"
    else
        echo "Gradle fallback skipped: no executable gradlew in the project and no gradle on PATH." >&2
        return 1
    fi
    output="$("$gradle_command" -p "$PROJECT_PATH" -q "$task_path" \
        --configuration kotlinCompilerClasspath \
        --dependency kotlin-compiler-embeddable 2>&1)" || status=$?
    if [[ "$status" != "0" ]]; then
        echo "Gradle fallback failed (exit $status): $gradle_command -q $task_path --configuration kotlinCompilerClasspath --dependency kotlin-compiler-embeddable" >&2
        printf '%s\n' "$output" | sed 's/^/  gradle: /' >&2
        return 1
    fi
    version="$(perl -ne 'if (/kotlin-compiler-embeddable:(\d+\.\d+\.\d+)/) { print "$1\n"; exit }' <<< "$output")"
    if [[ -z "$version" ]]; then
        echo "Gradle fallback found no kotlin-compiler-embeddable version in $task_path output:" >&2
        printf '%s\n' "$output" | sed 's/^/  gradle: /' >&2
        return 1
    fi
    printf '%s\n' "$version"
}

CONVENTION_PLUGIN_KOTLIN=0
if grep -Eq 'id\("[^"]+"\)' <<< "$module_plugins_text" &&
    ! grep -Eq 'org\.jetbrains\.kotlin|kotlin\("jvm"\)|kotlin\("multiplatform"\)|libs\.plugins\.[A-Za-z0-9_.]*kotlin' <<< "$module_plugins_text"; then
    CONVENTION_PLUGIN_KOTLIN=1
fi
if [[ "$IS_KMP" == "0" && "$CONVENTION_PLUGIN_KOTLIN" == "1" ]]; then
    echo "Error: module '$MODULE_PATH' applies Kotlin/JVM through a convention plugin; the installer cannot add the" >&2
    echo "mutflow plugin and its 'mutflow {}' block there. Apply id(\"io.github.anschnapp.mutflow\") version \"1.10.0\"" >&2
    echo "and 'mutflow { enabled = true }' in the convention plugin, or follow docs/how-to/manual-setup.md." >&2
    echo "Use --kmp for a Kotlin Multiplatform module. No files were changed." >&2
    exit 1
fi
# A literal plugin declaration in the module wins; otherwise the requested mode decides the kind.
EXPLICIT_KOTLIN_KIND=""
if grep -Eq 'kotlin\("multiplatform"\)|org\.jetbrains\.kotlin\.multiplatform' <<< "$module_plugins_text"; then
    EXPLICIT_KOTLIN_KIND="multiplatform"
elif grep -Eq 'kotlin\("jvm"\)|org\.jetbrains\.kotlin\.jvm' <<< "$module_plugins_text"; then
    EXPLICIT_KOTLIN_KIND="jvm"
fi
requested_kotlin_kind() {
    if [[ -n "$EXPLICIT_KOTLIN_KIND" ]]; then
        printf '%s\n' "$EXPLICIT_KOTLIN_KIND"
    elif [[ "$IS_KMP" == "1" ]]; then
        printf 'multiplatform\n'
    else
        printf 'jvm\n'
    fi
}

KOTLIN_PLUGIN_KIND=""
KOTLIN_PLUGIN_VERSION=""
KOTLIN_PLUGIN_SOURCE=""

if [[ -n "$KOTLIN_VERSION_OVERRIDE" ]]; then
    KOTLIN_PLUGIN_VERSION="$KOTLIN_VERSION_OVERRIDE"
    KOTLIN_PLUGIN_KIND="$(requested_kotlin_kind)"
    KOTLIN_PLUGIN_SOURCE="--kotlin-version"
elif grep -q 'kotlin("multiplatform")' <<< "$module_plugins_text"; then
    KOTLIN_PLUGIN_KIND="multiplatform"
    KOTLIN_PLUGIN_VERSION="$(sed -nE 's/.*kotlin\("multiplatform"\)[[:space:]]+version[[:space:]]+"([^"]+)".*/\1/p' <<< "$module_plugins_text" | head -n 1)"
    KOTLIN_PLUGIN_SOURCE="module build.gradle.kts"
elif grep -q 'kotlin("jvm")' <<< "$module_plugins_text"; then
    KOTLIN_PLUGIN_KIND="jvm"
    KOTLIN_PLUGIN_VERSION="$(sed -nE 's/.*kotlin\("jvm"\)[[:space:]]+version[[:space:]]+"([^"]+)".*/\1/p' <<< "$module_plugins_text" | head -n 1)"
    KOTLIN_PLUGIN_SOURCE="module build.gradle.kts"
elif KOTLIN_PLUGIN_VERSION="$(resolve_catalog_plugin_version "org.jetbrains.kotlin.multiplatform")"; then
    KOTLIN_PLUGIN_KIND="multiplatform"
    KOTLIN_PLUGIN_SOURCE="gradle/libs.versions.toml"
elif KOTLIN_PLUGIN_VERSION="$(resolve_catalog_plugin_version "org.jetbrains.kotlin.jvm")"; then
    KOTLIN_PLUGIN_KIND="jvm"
    KOTLIN_PLUGIN_SOURCE="gradle/libs.versions.toml"
elif included_catalog_record="$(resolve_included_build_catalogs)"; then
    KOTLIN_PLUGIN_VERSION="${included_catalog_record%%|*}"
    KOTLIN_PLUGIN_KIND="$(requested_kotlin_kind)"
    KOTLIN_PLUGIN_SOURCE="included-build catalog ${included_catalog_record#*|}"
elif KOTLIN_PLUGIN_VERSION="$(resolve_gradle_kotlin_version)"; then
    KOTLIN_PLUGIN_KIND="$(requested_kotlin_kind)"
    KOTLIN_PLUGIN_SOURCE="Gradle dependencyInsight kotlinCompilerClasspath"
fi

if [[ -z "$KOTLIN_PLUGIN_KIND" ]]; then
    echo "Error: could not resolve a Kotlin JVM or Multiplatform plugin pin." >&2
    echo "Looked in: --kotlin-version, module build.gradle.kts, root gradle/libs.versions.toml," >&2
    echo "the gradle/libs.versions.toml of build-logic, buildSrc and every settings.gradle.kts includeBuild(...)," >&2
    echo "versionCatalogs from(files(...)) paths in those settings files," >&2
    echo "and Gradle kotlinCompilerClasspath dependencyInsight." >&2
    echo "Retry with --kotlin-version X if the project applies Kotlin only through a convention plugin." >&2
    exit 1
fi
echo "Resolved Kotlin plugin pin: ${KOTLIN_PLUGIN_VERSION:-unpinned} (source: $KOTLIN_PLUGIN_SOURCE)"
if [[ "$CONVENTION_PLUGIN_KOTLIN" == "1" ]]; then
    echo "Detected Kotlin applied by a convention plugin; module plugins block will be preserved."
fi
if [[ "$IS_KMP" == "1" && "$KOTLIN_PLUGIN_KIND" != "multiplatform" ]]; then
    echo "Error: --kmp requires a Kotlin Multiplatform plugin in module '$MODULE_PATH'." >&2
    exit 1
fi
if [[ "$IS_KMP" == "0" && "$KOTLIN_PLUGIN_KIND" == "multiplatform" ]]; then
    echo "Error: use --kmp for Kotlin Multiplatform projects." >&2
    exit 1
fi
if [[ "$KOTLIN_PLUGIN_VERSION" != "$REQUIRED_KOTLIN_VERSION" ]]; then
    echo "Error: toolkit baseline uses mutflow 1.10.0 with Kotlin $REQUIRED_KOTLIN_VERSION; module '$MODULE_PATH' resolves '${KOTLIN_PLUGIN_VERSION:-an unpinned version}'." >&2
    exit 1
fi
MODULE_CATALOG_MUTFLOW=0
if module_catalog_mutflow_version="$(resolve_catalog_plugin_version "io.github.anschnapp.mutflow")"; then
    MODULE_CATALOG_MUTFLOW=1
    if [[ "$module_catalog_mutflow_version" != "$REQUIRED_MUTFLOW_VERSION" ]]; then
        echo "Error: the catalog mutflow plugin applied in '$build_file' resolves '${module_catalog_mutflow_version:-no version}', not the supported version $REQUIRED_MUTFLOW_VERSION." >&2
        exit 1
    fi
fi
if grep -q '"io\.github\.anschnapp\.mutflow"' "$build_file" &&
    ! grep -q 'mutation-testing: gated-kmp' "$build_file" &&
    ! grep -Eq 'id\("io.github.anschnapp.mutflow"\) version "1\.10\.0"' "$build_file"; then
    echo "Error: existing mutflow plugin is not pinned to the supported version 1.10.0." >&2
    exit 1
fi

if [[ "$IS_KMP" == "1" ]]; then
    if grep -q 'mutation-testing: gated-kmp' "$build_file"; then
        GATED=1
        if grep -Fq 'providers.gradleProperty("mutflow").isPresent' "$build_file"; then
            if ! LEGACY_GATE="$LEGACY_GATE_PREDICATE" \
                perl -0ne 'BEGIN { $found = 0 } $found = 1 if index($_, $ENV{LEGACY_GATE}) >= 0; END { exit($found ? 0 : 1) }' \
                "$build_file"; then
                echo "Error: the gated-kmp predicate in '$build_file' was edited; replace it manually as described in docs/how-to/manual-setup.md." >&2
                exit 1
            fi
            MIGRATE_LEGACY_GATE=1
        fi
    elif [[ "$GATED" == "0" && "$MODULE_CATALOG_MUTFLOW" == "0" ]] && ! grep -q '"io\.github\.anschnapp\.mutflow"' "$build_file"; then
        if [[ "$CONVENTION_PLUGIN_KOTLIN" == "1" ]] ||
            { [[ "$KOTLIN_PLUGIN_SOURCE" == "--kotlin-version" ]] && ! grep -q 'kotlin("multiplatform")' <<< "$module_plugins_text"; } ||
            [[ "$(python3 "$SCRIPT_DIR/classify-kmp-targets.py" "$build_file")" != "direct" ]]; then
            GATED=1
        fi
    fi
fi

root_build="$PROJECT_PATH/build.gradle.kts"
root_catalog_kotlin=""
root_catalog_mutflow=""
if [[ "$GATED" == "1" ]]; then
    if { grep -q 'id("io.github.anschnapp.mutflow")' "$build_file" || [[ "$MODULE_CATALOG_MUTFLOW" == "1" ]]; } &&
        ! grep -q 'mutation-testing: gated-kmp' "$build_file"; then
        echo "Error: migrate the existing directly applied mutflow plugin manually before enabling gated mode." >&2
        exit 1
    fi
    if [[ -L "$root_build" ]]; then
        echo "Error: refusing to modify a symlinked root build file '$root_build'." >&2
        exit 1
    fi
    if [[ -e "$root_build" && ! -f "$root_build" ]]; then
        echo "Error: root build path '$root_build' is not a regular file." >&2
        exit 1
    fi
    if [[ ! -f "$root_build" && -e "$PROJECT_PATH/build.gradle" ]]; then
        echo "Error: gated mode does not modify a Groovy root build; use manual setup." >&2
        exit 1
    fi
    root_plugins_text=""
    if [[ -f "$root_build" ]] && ! root_plugins_text="$(plugins_block_text "$root_build")"; then
        echo "Error: gated mode requires a top-level root plugins block; use manual setup." >&2
        exit 1
    fi
    if [[ -f "$root_build" ]] && grep -q 'io.github.anschnapp.mutflow' "$root_build" &&
        ! grep -Eq 'id\("io.github.anschnapp.mutflow"\) version "1\.10\.0" apply false' "$root_build"; then
        echo "Error: root mutflow plugin must be pinned to 1.10.0 with apply false." >&2
        exit 1
    fi
    if [[ -f "$root_build" ]]; then
        original_build_file="$build_file"
        build_file="$root_build"
        root_catalog_kotlin="$(resolve_catalog_plugin_version "org.jetbrains.kotlin.multiplatform" || true)"
        root_catalog_mutflow="$(resolve_catalog_plugin_version "io.github.anschnapp.mutflow" || true)"
        build_file="$original_build_file"
        if [[ -n "$root_catalog_mutflow" && "$root_catalog_mutflow" != "$REQUIRED_MUTFLOW_VERSION" ]]; then
            echo "Error: root catalog mutflow pin '$root_catalog_mutflow' conflicts with $REQUIRED_MUTFLOW_VERSION." >&2
            exit 1
        fi
        if [[ -n "$root_catalog_kotlin" && "$root_catalog_kotlin" != "$REQUIRED_KOTLIN_VERSION" ]]; then
            echo "Error: root Kotlin catalog pin '$root_catalog_kotlin' conflicts with $REQUIRED_KOTLIN_VERSION." >&2
            exit 1
        fi
        root_direct_kotlin="$(sed -nE 's/.*(kotlin\("multiplatform"\)|id\("org\.jetbrains\.kotlin\.multiplatform"\))[[:space:]]+version[[:space:]]+"([^"]+)".*/\2/p' <<< "$root_plugins_text" | head -n 1)"
        if [[ -n "$root_direct_kotlin" && "$root_direct_kotlin" != "$REQUIRED_KOTLIN_VERSION" ]]; then
            echo "Error: root Kotlin pin '$root_direct_kotlin' conflicts with $REQUIRED_KOTLIN_VERSION." >&2
            exit 1
        fi
        if [[ -z "$root_direct_kotlin" && -z "$root_catalog_kotlin" ]] &&
            grep -Eq 'kotlin\("multiplatform"\)|id\("org\.jetbrains\.kotlin\.multiplatform"\)' <<< "$root_plugins_text"; then
            echo "Error: gated mode cannot verify the root Kotlin plugin pin; use manual setup." >&2
            exit 1
        fi
    fi
    echo "KMP mode: gated (mixed or unknown target set)."
fi
if [[ -d "$PROJECT_PATH/buildSrc/src/main/kotlin/io/omp/mutation" ||
      -d "$PROJECT_PATH/buildSrc/src/test/kotlin/io/omp/mutation" ]]; then
    echo "Error: legacy io.omp.mutation sources found. Follow the schema 3 migration guide before installing ch.trancee.mutation." >&2
    exit 1
fi

# --- Render Gradle edits. Preview and install both use these exact contents. ---
# Command substitution strips trailing newlines, so filters append a sentinel that is removed afterwards.
filter_into() {
    local __target="$1" __input="$2" __filtered
    shift 2
    __filtered="$(printf '%s' "$__input" | "$@"; printf x)"
    printf -v "$__target" '%s' "${__filtered%x}"
}

# Applies a build-file editor command to $2 and stores the result in the variable named $1.
edit_into() {
    local __target="$1" __input="$2" __edited
    shift 2
    if ! __edited="$(printf '%s' "$__input" | python3 "$BUILD_EDITOR" "$@" && printf x)"; then
        echo "Error: could not render the build file edit '$1'; use manual setup. No files were changed." >&2
        exit 1
    fi
    printf -v "$__target" '%s' "${__edited%x}"
}

read_into() {
    local __target="$1" __content
    __content="$(cat -- "$2"; printf x)"
    printf -v "$__target" '%s' "${__content%x}"
}

contains_line() {
    grep -q -- "$2" <<< "$1"
}

EDIT_NOTES=()
RESULTS_BUILD_PATH=".mutation-testing/mutation-results-src"
SETTINGS_FILE="$PROJECT_PATH/settings.gradle.kts"
SETTINGS_EXISTS=0
SETTINGS_CURRENT=""
SETTINGS_NEW=""
MODULE_CURRENT=""
MODULE_NEW=""
ROOT_EXISTS=0
ROOT_CURRENT=""
ROOT_NEW=""

render_settings() {
    local root_name
    if [[ -f "$SETTINGS_FILE" ]]; then
        SETTINGS_EXISTS=1
        read_into SETTINGS_CURRENT "$SETTINGS_FILE"
    fi
    SETTINGS_NEW="$SETTINGS_CURRENT"
    if [[ "$SETTINGS_EXISTS" == "0" && -f "$PROJECT_PATH/settings.gradle" ]]; then
        SETTINGS_FILE="$PROJECT_PATH/settings.gradle"
        SETTINGS_EXISTS=1
        read_into SETTINGS_CURRENT "$SETTINGS_FILE"
        SETTINGS_NEW="$SETTINGS_CURRENT"
        EDIT_NOTES+=("Existing Groovy settings.gradle — only adding the results included build")
    elif [[ "$SETTINGS_EXISTS" == "0" ]]; then
        if [[ "$IS_KMP" == "1" ]]; then
            root_name='rootProject.name = "my-kmp-app"'
        else
            root_name='rootProject.name = "my-jvm-project"'
        fi
        SETTINGS_NEW="pluginManagement {
    repositories {
        mavenCentral()
        gradlePluginPortal()
    }
}

$root_name
"
        EDIT_NOTES+=("Created settings.gradle.kts with pluginManagement")
    elif contains_line "$SETTINGS_CURRENT" "pluginManagement"; then
        EDIT_NOTES+=("pluginManagement already present — skipping")
    else
        SETTINGS_NEW="pluginManagement {
    repositories {
        mavenCentral()
        gradlePluginPortal()
    }
}

$SETTINGS_CURRENT"
        EDIT_NOTES+=("Added pluginManagement block")
    fi
    if ! contains_line "$SETTINGS_NEW" "$RESULTS_BUILD_PATH"; then
        if [[ -n "$SETTINGS_NEW" && "$SETTINGS_NEW" != *$'\n' ]]; then
            SETTINGS_NEW+=$'\n'
        fi
        SETTINGS_NEW+=$'\n'"includeBuild(\"$RESULTS_BUILD_PATH\")"$'\n'
        EDIT_NOTES+=("Included the typed results build $RESULTS_BUILD_PATH")
    fi
}

# The root catalog is used when it is the project's only catalog source; custom
# versionCatalogs declarations keep the literal pins.
CATALOG_EDITOR="$SCRIPT_DIR/edit-version-catalog.py"
USE_CATALOG=0
CATALOG_CURRENT=""
CATALOG_NEW=""
if [[ -f "$version_catalog" && ! -L "$version_catalog" ]] &&
    { [[ ! -f "$SETTINGS_FILE" ]] || ! strip_kotlin_comments "$SETTINGS_FILE" | grep -q 'versionCatalogs'; }; then
    USE_CATALOG=1
    read_into CATALOG_CURRENT "$version_catalog"
    CATALOG_NEW="$CATALOG_CURRENT"
fi

# Adds a catalog entry to CATALOG_NEW (see edit-version-catalog.py ensure-*) and prints its accessor.
catalog_reference() {
    local kind="$1" alias_name="$2" coordinate="$3" version_key="$4" version="$5" edited
    if ! edited="$(printf '%s' "$CATALOG_NEW" | python3 "$CATALOG_EDITOR" "ensure-$kind" \
        "$alias_name" "$coordinate" "$version_key" "$version" && printf x)"; then
        echo "Error: could not add $coordinate to gradle/libs.versions.toml; use manual setup. No files were changed." >&2
        exit 1
    fi
    CATALOG_NEW="${edited%x}"
    CATALOG_ACCESSOR="$(printf '%s' "$CATALOG_NEW" | python3 "$CATALOG_EDITOR" accessor "$kind" "$coordinate")"
}

render_root_build() {
    if [[ -f "$root_build" ]]; then
        ROOT_EXISTS=1
        read_into ROOT_CURRENT "$root_build"
    fi
    ROOT_NEW="$ROOT_CURRENT"
    [[ "$ROOT_EXISTS" == "1" ]] || ROOT_NEW=$'plugins {\n}\n'
    if [[ -z "$root_catalog_mutflow" ]] && ! contains_line "$ROOT_NEW" 'io.github.anschnapp.mutflow'; then
        if [[ "$USE_CATALOG" == "1" ]]; then
            catalog_reference plugin mutflow io.github.anschnapp.mutflow mutflow "$REQUIRED_MUTFLOW_VERSION"
            edit_into ROOT_NEW "$ROOT_NEW" add-to-plugins "alias($CATALOG_ACCESSOR) apply false"
        else
            edit_into ROOT_NEW "$ROOT_NEW" add-to-plugins 'id("io.github.anschnapp.mutflow") version "1.10.0" apply false'
        fi
    fi
    if [[ -z "$root_catalog_kotlin" ]] &&
        ! grep -Eq 'kotlin\("multiplatform"\)|org\.jetbrains\.kotlin\.multiplatform' <<< "$ROOT_NEW"; then
        if [[ "$USE_CATALOG" == "1" ]]; then
            catalog_reference plugin kotlin-multiplatform org.jetbrains.kotlin.multiplatform kotlin "$REQUIRED_KOTLIN_VERSION"
            edit_into ROOT_NEW "$ROOT_NEW" add-to-plugins "alias($CATALOG_ACCESSOR) apply false"
        else
            edit_into ROOT_NEW "$ROOT_NEW" add-to-plugins 'kotlin("multiplatform") version "2.5.0" apply false'
        fi
    fi
}

GATED_MUTFLOW_ANCHOR='extensions.configure<io.github.anschnapp.mutflow.gradle.MutflowExtension> {'
GATED_KOTLIN_ANCHOR='extensions.configure<org.jetbrains.kotlin.gradle.dsl.KotlinMultiplatformExtension> {'
GATED_COMMON_DEPENDENCIES='        // Keep MutFlow out of commonMain, commonTest and non-JVM dependency resolution.
        commonDependencies.set(false)'
GATED_HIERARCHY_TEMPLATE='        // MutFlow 1.10.0 adds dependsOn edges that turn off the implicit default hierarchy
        // (anschnapp/mutflow#56). Delete the next line if this module configures its own hierarchy.
        applyDefaultHierarchyTemplate()'
GATED_JVM_TEST_EXCLUDE='        // Gated runs compile the MutationScope typealias instead: from src/mutflowTest/kotlin,
        // or generated in the aggregate module.
        sourceSets.matching { it.name == "jvmTest" }.configureEach {
            kotlin.exclude("**/MutationScope.jvm.kt")
        }'

# Inserts $3 after the first line of $2 (the anchor) that follows the gated-kmp marker.
insert_after_gated_anchor() {
    local __target="$1" __input="$2" __inserted
    if ! __inserted="$(printf '%s' "$__input" | ANCHOR="$3" INSERT="$4" perl -0e '
        my $text = do { local $/; <STDIN> };
        my $marker = index($text, "mutation-testing: gated-kmp");
        my $anchor = index($text, $ENV{ANCHOR}, $marker);
        exit 1 if $marker < 0 || $anchor < 0;
        my $line_end = index($text, "\n", $anchor);
        exit 1 if $line_end < 0;
        substr($text, $line_end + 1, 0) = "$ENV{INSERT}\n";
        print $text;
    ' && printf x)"; then
        return 1
    fi
    printf -v "$__target" '%s' "${__inserted%x}"
}

# Brings an unedited gated-kmp block from an earlier install up to the current settings.
upgrade_gated_block() {
    local __target="$1" __content="$2"
    if ! contains_line "$__content" 'commonDependencies'; then
        if ! insert_after_gated_anchor __content "$__content" "$GATED_MUTFLOW_ANCHOR" "$GATED_COMMON_DEPENDENCIES"; then
            echo "Error: the gated-kmp block in '$build_file' was edited; add commonDependencies.set(false) manually as described in docs/how-to/manual-setup.md. No files were changed." >&2
            exit 1
        fi
        EDIT_NOTES+=("Set commonDependencies = false in the gated KMP block")
    fi
    if ! contains_line "$__content" 'applyDefaultHierarchyTemplate' &&
        ! contains_line "$__content" 'applyHierarchyTemplate' &&
        ! contains_line "$__content" 'anschnapp/mutflow#56'; then
        if ! insert_after_gated_anchor __content "$__content" "$GATED_KOTLIN_ANCHOR" "$GATED_HIERARCHY_TEMPLATE"; then
            echo "Error: the gated-kmp block in '$build_file' was edited; add applyDefaultHierarchyTemplate() manually as described in docs/how-to/manual-setup.md. No files were changed." >&2
            exit 1
        fi
        EDIT_NOTES+=("Applied the default Kotlin hierarchy template in the gated KMP block")
    fi
    if ! contains_line "$__content" 'MutationScope.jvm.kt'; then
        if ! insert_after_gated_anchor __content "$__content" "$GATED_KOTLIN_ANCHOR" "$GATED_JVM_TEST_EXCLUDE"; then
            echo "Error: the gated-kmp block in '$build_file' was edited; exclude **/MutationScope.jvm.kt from jvmTest manually as described in docs/how-to/manual-setup.md. No files were changed." >&2
            exit 1
        fi
        EDIT_NOTES+=("Excluded the MutationScope JVM passthrough from gated jvmTest compilations")
    fi
    printf -v "$__target" '%s' "$__content"
}

render_module_build() {
    local content="$1"
    if [[ "$GATED" == "0" && "$CONVENTION_PLUGIN_KOTLIN" == "0" && "$MODULE_CATALOG_MUTFLOW" == "0" ]] &&
        ! contains_line "$content" '"io\.github\.anschnapp\.mutflow"'; then
        if [[ "$USE_CATALOG" == "1" ]]; then
            catalog_reference plugin mutflow io.github.anschnapp.mutflow mutflow "$REQUIRED_MUTFLOW_VERSION"
            edit_into content "$content" add-to-plugins "alias($CATALOG_ACCESSOR)"
        else
            edit_into content "$content" add-to-plugins 'id("io.github.anschnapp.mutflow") version "1.10.0"'
        fi
        EDIT_NOTES+=("Added mutflow plugin")
    fi
    if [[ "$GATED" == "0" ]] && ! contains_line "$content" 'mutation-results.gradle.kts'; then
        edit_into content "$content" apply-after-plugins \
            'apply(from = rootProject.file(".mutation-testing/mutation-results.gradle.kts"))'
        EDIT_NOTES+=("Applied mutation-results.gradle.kts")
    fi
    if [[ "$GATED" == "1" ]]; then
        if [[ "$MIGRATE_LEGACY_GATE" == "1" ]]; then
            LEGACY_GATE="$LEGACY_GATE_PREDICATE" CURRENT_GATE="$GATE_PREDICATE" \
                filter_into content "$content" perl -0pe 's/\Q$ENV{LEGACY_GATE}\E/$ENV{CURRENT_GATE}/'
            EDIT_NOTES+=("Updated the gated KMP predicate to honour explicit false values")
        elif ! contains_line "$content" 'mutation-testing: gated-kmp'; then
            content+=$'\n// mutation-testing: gated-kmp\n'"$GATE_PREDICATE"
            content+='if (mutationTestingEnabled) {
    pluginManager.apply("io.github.anschnapp.mutflow")
    apply(from = rootProject.file(".mutation-testing/mutation-results.gradle.kts"))
    '"$GATED_MUTFLOW_ANCHOR"'
'"$GATED_COMMON_DEPENDENCIES"'
        // Add fully qualified production targets here.
    }
    '"$GATED_KOTLIN_ANCHOR"'
'"$GATED_JVM_TEST_EXCLUDE"'
'"$GATED_HIERARCHY_TEMPLATE"'
        if (targets.withType<org.jetbrains.kotlin.gradle.targets.jvm.KotlinJvmTarget>().isEmpty()) {
            jvm()
        }
        targets.withType<org.jetbrains.kotlin.gradle.targets.jvm.KotlinJvmTarget>().configureEach {
            compilations.named("test") {
                defaultSourceSet.kotlin.srcDir("src/mutflowTest/kotlin")
            }
        }
    }
}
'
            EDIT_NOTES+=("Added gated KMP mutation configuration")
        fi
        upgrade_gated_block content "$content"
    elif [[ "$IS_KMP" == "1" ]]; then
        if [[ "$CONVENTION_PLUGIN_KOTLIN" == "0" ]] && ! contains_line "$content" '^mutflow {'; then
            content+='
mutflow {
    enabled = true
}
'
            EDIT_NOTES+=("Added mutflow KMP configuration (dedicated mutflow JVM test task)")
        fi
    else
        if [[ "$JUNIT4_MODE" == "1" ]]; then
            junit4_accessor=""
            if [[ "$USE_CATALOG" == "1" ]]; then
                junit4_accessor="$(printf '%s' "$CATALOG_NEW" | python3 "$CATALOG_EDITOR" accessor library \
                    io.github.anschnapp.mutflow:mutflow-junit4 2>/dev/null || true)"
            fi
            if ! contains_line "$content" 'mutflow-junit4' &&
                { [[ -z "$junit4_accessor" ]] || ! grep -Fq "($junit4_accessor)" <<< "$content"; }; then
                if [[ "$USE_CATALOG" == "1" ]]; then
                    catalog_reference library mutflow-junit4 io.github.anschnapp.mutflow:mutflow-junit4 mutflow \
                        "$REQUIRED_MUTFLOW_VERSION"
                    edit_into content "$content" add-to-dependencies "testImplementation($CATALOG_ACCESSOR)"
                else
                    edit_into content "$content" add-to-dependencies \
                        'testImplementation("io.github.anschnapp.mutflow:mutflow-junit4:1.10.0")'
                fi
                EDIT_NOTES+=("Added MutFlow JUnit 4 runner")
            fi
            if ! contains_line "$content" 'mutationTest.junitFramework'; then
                content+='
extra["mutationTest.junitFramework"] = "junit4"
'
            fi
        else
            if ! contains_line "$content" 'junit-jupiter-api'; then
                edit_into content "$content" add-to-dependencies \
                    'testImplementation("org.junit.jupiter:junit-jupiter-api:6.1.3")' \
                    'testImplementation("org.junit.platform:junit-platform-launcher:6.1.3")'
                EDIT_NOTES+=("Added JUnit 6 dependencies")
            fi
        fi
        if [[ "$CONVENTION_PLUGIN_KOTLIN" == "0" ]] && ! contains_line "$content" '^mutflow {'; then
            content+='
mutflow {
    enabled = true
}
'
            EDIT_NOTES+=("Added mutflow configuration")
        fi
    fi
    if [[ "$IS_KMP" == "0" && "$JUNIT4_MODE" == "0" ]] && ! contains_line "$content" 'useJUnitPlatform'; then
        content+='
tasks.withType<org.gradle.api.tasks.testing.Test>().configureEach {
    useJUnitPlatform()
}
'
        EDIT_NOTES+=("Enabled JUnit Platform")
    fi
    MODULE_NEW="$content"
}

render_settings
read_into MODULE_CURRENT "$build_file"
module_base="$MODULE_CURRENT"
if [[ "$GATED" == "1" ]]; then
    render_root_build
    if [[ "$root_build" -ef "$build_file" ]]; then
        module_base="$ROOT_NEW"
    fi
fi
render_module_build "$module_base"

project_relative() {
    printf '%s\n' "${1#"$PROJECT_PATH"/}"
}

# Prints a unified diff from the current file (or /dev/null) to the rendered content; never writes.
print_edit() {
    local path="$1" exists="$2" current="$3" desired="$4" relative status=0
    [[ "$exists" == "1" && "$current" == "$desired" ]] && return 0
    relative="$(project_relative "$path")"
    if [[ "$exists" == "1" ]]; then
        diff -u -L "a/$relative" -L "b/$relative" <(printf '%s' "$current") <(printf '%s' "$desired") || status=$?
    else
        diff -u -L /dev/null -L "b/$relative" /dev/null <(printf '%s' "$desired") || status=$?
    fi
    if [[ "$status" -gt 1 ]]; then
        echo "Error: could not render the preview diff for '$relative'." >&2
        exit 1
    fi
}

write_edit() {
    local path="$1" exists="$2" current="$3" desired="$4"
    [[ "$exists" == "1" && "$current" == "$desired" ]] && return 0
    printf '%s' "$desired" > "$path"
}

print_gradle_edits() {
    print_edit "$SETTINGS_FILE" "$SETTINGS_EXISTS" "$SETTINGS_CURRENT" "$SETTINGS_NEW"
    if [[ "$GATED" == "1" && ! "$root_build" -ef "$build_file" ]]; then
        print_edit "$root_build" "$ROOT_EXISTS" "$ROOT_CURRENT" "$ROOT_NEW"
    fi
    print_edit "$build_file" 1 "$MODULE_CURRENT" "$MODULE_NEW"
    if [[ "$USE_CATALOG" == "1" ]]; then
        print_edit "$version_catalog" 1 "$CATALOG_CURRENT" "$CATALOG_NEW"
    fi
}

manager_args=(--bootstrap "$PROJECT_PATH")
if [[ "$ROBOLECTRIC_MODE" == "1" ]]; then
    manager_args+=(--robolectric-module "${module_relative_path:-.}")
fi

if [[ "$PRINT_SNIPPET" == "1" ]]; then
    echo "Print-only install preview; no files will be changed."
    echo ""
    echo "Toolkit-managed files (manage-installation.py --dry-run):"
    python3 "$SCRIPT_DIR/manage-installation.py" "${manager_args[@]}" --dry-run
    echo ""
    echo "Gradle edits (unified diff of the exact content install writes):"
    echo "--- BEGIN GRADLE EDITS ---"
    print_gradle_edits
    echo "--- END GRADLE EDITS ---"
    exit 0
fi

echo "Bootstrapping mutation testing into: $PROJECT_PATH"
echo "Mode: $( ((IS_KMP)) && echo "KMP" || echo "JVM" )"
echo "Module: $MODULE_PATH"
if [[ "$JUNIT4_MODE" == "1" ]]; then
    echo "Test framework: JUnit 4"
else
    echo "Test framework: JUnit 6"
fi

# --- Install toolkit-managed payload and both native client adapters ---
echo ""
echo "Checking and installing toolkit-managed files..."
python3 "$SCRIPT_DIR/manage-installation.py" "${manager_args[@]}" --dry-run
python3 "$SCRIPT_DIR/manage-installation.py" "${manager_args[@]}"

# --- Write the rendered Gradle edits ---
echo ""
echo "Configuring Gradle build files..."
write_edit "$SETTINGS_FILE" "$SETTINGS_EXISTS" "$SETTINGS_CURRENT" "$SETTINGS_NEW"
if [[ "$GATED" == "1" && ! "$root_build" -ef "$build_file" ]]; then
    write_edit "$root_build" "$ROOT_EXISTS" "$ROOT_CURRENT" "$ROOT_NEW"
fi
write_edit "$build_file" 1 "$MODULE_CURRENT" "$MODULE_NEW"
if [[ "$USE_CATALOG" == "1" ]]; then
    write_edit "$version_catalog" 1 "$CATALOG_CURRENT" "$CATALOG_NEW"
    [[ "$CATALOG_CURRENT" == "$CATALOG_NEW" ]] || EDIT_NOTES+=("Added MutFlow entries to gradle/libs.versions.toml")
fi
for note in ${EDIT_NOTES[@]+"${EDIT_NOTES[@]}"}; do
    echo "  $note"
done

KOTLIN_VERSION="$REQUIRED_KOTLIN_VERSION"
echo "  Verified toolkit Kotlin $KOTLIN_VERSION baseline"

# --- Step 3b: The manager synchronized the typed results included build ---
echo ""
echo "Typed mutation-results sources are installed as the included build $RESULTS_BUILD_PATH/"

# --- Step 4: Summary ---
echo ""
echo "✅ Bootstrap complete!"
echo "Installed paths:"
echo "  $PROJECT_PATH/.mutation-testing/ — shared payload, manifest and typed results build"
echo "  $PROJECT_PATH/.omp/agents/ and .omp/skills/ — OMP-native adapter"
echo "  $PROJECT_PATH/.github/agents/ and .github/skills/ — Copilot-native adapter"
echo ""
echo "Next steps:"
if [[ "$MODULE_PATH" != ":" ]]; then
    echo "  1. Run: /mutation-testing $PROJECT_PATH --module $MODULE_PATH"
else
    echo "  1. Run: /mutation-testing $PROJECT_PATH"
fi
if [[ "$GATED" == "1" ]]; then
    echo "     The saboteur agent will configure FQN targets and share commonTest suites"
    echo "     through the MutationScope shim, or write mutflowTest copies when it cannot."
    echo "     Enable mutation testing with -Pmutflow."
else
    echo "     The saboteur agent will annotate @MutationTarget and configure the selected test integration"
fi
if [[ "$JUNIT4_MODE" == "1" ]]; then
    if [[ "$ROBOLECTRIC_MODE" == "1" ]]; then
        echo "     Robolectric mutation tests use @RunWith(MutFlowRobolectricTestRunner::class)"
        echo "     and @MutFlowTest(wrapTestMethods = true); configure Robolectric separately"
    else
        echo "     For JUnit 4, test classes use @RunWith(MutFlowRunner::class)"
    fi
fi
if [[ "$MODULE_PATH" == ":" ]]; then
    gradle_task="mutationResults"
else
    gradle_task="${MODULE_PATH}:mutationResults"
fi
gradle_command="gradle"
if [[ -x "$PROJECT_PATH/gradlew" ]]; then
    gradle_command="./gradlew"
fi
gate_argument=""
if [[ "$GATED" == "1" ]]; then
    gate_argument="-Pmutflow "
fi
echo "  2. The executor runs: $gradle_command $gate_argument$gradle_task"
echo "  3. The auditor parses the results and reports the score"
echo "  4. The refactor specialist proposes boundary tests for survivors"
echo "  5. Copilot CLI: restart or run /skills reload, then use /mutation-testing"
echo ""
printf 'Or run directly: cd %q && %s %s%s\n' "$PROJECT_PATH" "$gradle_command" "$gate_argument" "$gradle_task"
