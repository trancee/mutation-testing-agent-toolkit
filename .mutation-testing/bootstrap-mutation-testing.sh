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
if ! grep -q '^plugins {$' "$build_file"; then
    echo "Error: bootstrap requires a conventional multiline plugins block; use manual setup for other layouts." >&2
    exit 1
fi
REQUIRED_KOTLIN_VERSION="2.4.21"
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

catalog_version_value() {
    local expected_name="$1"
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
            if (key != expected_name) next
            value = line
            sub(/^[^=]*=[[:space:]]*/, "", value)
            if (match(value, /"[^"]*"/)) {
                print substr(value, RSTART + 1, RLENGTH - 2)
            }
            exit
        }
    ' "$version_catalog"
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
                plugin_version="$(catalog_version_value "$version_ref")"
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

catalog_version_value_from_file() {
    local catalog_file="$1"
    local expected_name="$2"
    [[ -f "$catalog_file" ]] || return 1
    awk -v expected_name="$expected_name" '
        /^\[versions\][[:space:]]*$/ { in_versions = 1; next }
        /^\[/ { in_versions = 0; next }
        in_versions {
            line = $0
            sub(/[[:space:]]+#.*/, "", line)
            key = line
            sub(/=.*/, "", key)
            sub(/^[[:space:]]*/, "", key)
            sub(/[[:space:]]*$/, "", key)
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

resolve_included_build_catalogs() {
    local catalog_file value settings_file="$PROJECT_PATH/settings.gradle.kts"
    local candidates=(
        "$PROJECT_PATH/build-logic/gradle/libs.versions.toml"
        "$PROJECT_PATH/buildSrc/gradle/libs.versions.toml"
    )
    if [[ -f "$settings_file" ]]; then
        while IFS= read -r included_path; do
            [[ -n "$included_path" ]] || continue
            candidates+=("$PROJECT_PATH/$included_path/gradle/libs.versions.toml")
        done < <(sed -nE 's/.*includeBuild\(["'\'']([^"'\'']+)["'\'']\).*/\1/p' "$settings_file")
    fi
    for catalog_file in "${candidates[@]}"; do
        value="$(catalog_version_value_from_file "$catalog_file" kotlin)"
        if [[ -n "$value" ]]; then
            printf '%s\n' "$value"
            KOTLIN_PLUGIN_SOURCE="included-build catalog $catalog_file"
            return 0
        fi
    done
    return 1
}

resolve_gradle_kotlin_version() {
    local gradle_command output
    if [[ -x "$PROJECT_PATH/gradlew" ]]; then
        gradle_command="$PROJECT_PATH/gradlew"
    elif command -v gradle >/dev/null 2>&1; then
        gradle_command="gradle"
    else
        return 1
    fi
    output="$("$gradle_command" -p "$PROJECT_PATH" -q "$MODULE_PATH:dependencyInsight" \
        --configuration kotlinCompilerClasspath \
        --dependency kotlin-compiler-embeddable 2>/dev/null)" || return 1
    sed -nE 's/.*kotlin-compiler-embeddable:([0-9]+\.[0-9]+\.[0-9]+).*/\1/p' <<< "$output" | head -n 1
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

resolve_kotlin_catalog_value() {
    local catalog_file="$1"
    local value
    value="$(catalog_version_value_from_file "$catalog_file" kotlin)"
    [[ -n "$value" ]] || value="$(catalog_version_value_from_file "$catalog_file" "kotlin-version")"
    printf '%s\n' "$value"
}

KOTLIN_PLUGIN_KIND=""
KOTLIN_PLUGIN_VERSION=""
KOTLIN_PLUGIN_SOURCE=""

if [[ -n "$KOTLIN_VERSION_OVERRIDE" ]]; then
    KOTLIN_PLUGIN_VERSION="$KOTLIN_VERSION_OVERRIDE"
    KOTLIN_PLUGIN_KIND="multiplatform"
    if grep -q 'kotlin("jvm")' "$build_file"; then
        KOTLIN_PLUGIN_KIND="jvm"
    fi
    KOTLIN_PLUGIN_SOURCE="--kotlin-version"
elif grep -q 'kotlin("multiplatform")' "$build_file"; then
    KOTLIN_PLUGIN_KIND="multiplatform"
    KOTLIN_PLUGIN_VERSION="$(sed -nE 's/.*kotlin\("multiplatform"\)[[:space:]]+version[[:space:]]+"([^"]+)".*/\1/p' "$build_file" | head -n 1)"
    KOTLIN_PLUGIN_SOURCE="module build.gradle.kts"
elif grep -q 'kotlin("jvm")' "$build_file"; then
    KOTLIN_PLUGIN_KIND="jvm"
    KOTLIN_PLUGIN_VERSION="$(sed -nE 's/.*kotlin\("jvm"\)[[:space:]]+version[[:space:]]+"([^"]+)".*/\1/p' "$build_file" | head -n 1)"
    KOTLIN_PLUGIN_SOURCE="module build.gradle.kts"
elif KOTLIN_PLUGIN_VERSION="$(resolve_catalog_plugin_version "org.jetbrains.kotlin.multiplatform")"; then
    KOTLIN_PLUGIN_KIND="multiplatform"
    KOTLIN_PLUGIN_SOURCE="gradle/libs.versions.toml"
elif KOTLIN_PLUGIN_VERSION="$(resolve_catalog_plugin_version "org.jetbrains.kotlin.jvm")"; then
    KOTLIN_PLUGIN_KIND="jvm"
    KOTLIN_PLUGIN_SOURCE="gradle/libs.versions.toml"
elif KOTLIN_PLUGIN_VERSION="$(resolve_included_build_catalogs)"; then
    if [[ "$IS_KMP" == "1" ]]; then
        KOTLIN_PLUGIN_KIND="multiplatform"
    else
        KOTLIN_PLUGIN_KIND="jvm"
    fi
    KOTLIN_PLUGIN_SOURCE="included-build catalog"
else
    KOTLIN_PLUGIN_VERSION="$(resolve_gradle_kotlin_version || true)"
    if [[ -n "$KOTLIN_PLUGIN_VERSION" ]]; then
        KOTLIN_PLUGIN_KIND="multiplatform"
        if grep -q 'kotlin("jvm")' "$build_file"; then
            KOTLIN_PLUGIN_KIND="jvm"
        fi
        KOTLIN_PLUGIN_SOURCE="Gradle dependencyInsight kotlinCompilerClasspath"
    fi
fi

if [[ -z "$KOTLIN_PLUGIN_KIND" ]]; then
    echo "Error: could not resolve a Kotlin JVM or Multiplatform plugin pin." >&2
    echo "Looked in: --kotlin-version, module build.gradle.kts, root gradle/libs.versions.toml," >&2
    echo "included-build catalogs (build-logic, buildSrc, and includeBuild/versionCatalog entries)," >&2
    echo "and Gradle kotlinCompilerClasspath dependencyInsight." >&2
    echo "Retry with --kotlin-version X if the project applies Kotlin only through a convention plugin." >&2
    exit 1
fi
CONVENTION_PLUGIN_KOTLIN=0
if grep -q '^plugins {' "$build_file" &&
    grep -Eq 'id\("[^"]+"\)' "$build_file" &&
    ! grep -Eq 'org\.jetbrains\.kotlin|kotlin\("jvm"\)|kotlin\("multiplatform"\)' "$build_file"; then
    CONVENTION_PLUGIN_KOTLIN=1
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
    echo "Error: toolkit baseline uses mutflow 1.7.1 with Kotlin $REQUIRED_KOTLIN_VERSION; module '$MODULE_PATH' resolves '${KOTLIN_PLUGIN_VERSION:-an unpinned version}'." >&2
    exit 1
fi
if grep -q 'io.github.anschnapp.mutflow' "$build_file" &&
    ! grep -q 'mutation-testing: gated-kmp' "$build_file" &&
    ! grep -Eq 'id\("io.github.anschnapp.mutflow"\) version "1\.7\.1"' "$build_file"; then
    echo "Error: existing mutflow plugin is not pinned to the supported version 1.7.1." >&2
    exit 1
fi

if [[ "$IS_KMP" == "1" ]]; then
    if grep -q 'mutation-testing: gated-kmp' "$build_file"; then
        GATED=1
    elif [[ "$GATED" == "0" ]] && ! grep -q 'io.github.anschnapp.mutflow' "$build_file"; then
        if [[ "$CONVENTION_PLUGIN_KOTLIN" == "1" ]] ||
            { [[ "$KOTLIN_PLUGIN_SOURCE" == "--kotlin-version" ]] && ! grep -q 'kotlin("multiplatform")' "$build_file"; } ||
            [[ "$(python3 "$SCRIPT_DIR/classify-kmp-targets.py" "$build_file")" != "direct" ]]; then
            GATED=1
        fi
    fi
fi

root_build="$PROJECT_PATH/build.gradle.kts"
root_catalog_kotlin=""
if [[ "$GATED" == "1" ]]; then
    if grep -q 'id("io.github.anschnapp.mutflow")' "$build_file" &&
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
    if [[ -f "$root_build" ]] && ! grep -q '^plugins {$' "$root_build"; then
        echo "Error: gated mode requires a conventional multiline root plugins block; use manual setup." >&2
        exit 1
    fi
    if [[ -f "$root_build" ]] && grep -q 'io.github.anschnapp.mutflow' "$root_build" &&
        ! grep -Eq 'id\("io.github.anschnapp.mutflow"\) version "1\.7\.1" apply false' "$root_build"; then
        echo "Error: root mutflow plugin must be pinned to 1.7.1 with apply false." >&2
        exit 1
    fi
    if [[ -f "$root_build" ]]; then
        original_build_file="$build_file"
        build_file="$root_build"
        root_catalog_kotlin="$(resolve_catalog_plugin_version "org.jetbrains.kotlin.multiplatform" || true)"
        root_catalog_mutflow="$(resolve_catalog_plugin_version "io.github.anschnapp.mutflow" || true)"
        build_file="$original_build_file"
        if [[ -n "$root_catalog_mutflow" ]]; then
            echo "Error: gated mode requires manual setup for a catalog-declared root mutflow plugin." >&2
            exit 1
        fi
        if [[ -n "$root_catalog_kotlin" && "$root_catalog_kotlin" != "$REQUIRED_KOTLIN_VERSION" ]]; then
            echo "Error: root Kotlin catalog pin '$root_catalog_kotlin' conflicts with $REQUIRED_KOTLIN_VERSION." >&2
            exit 1
        fi
        root_direct_kotlin="$(sed -nE 's/.*(kotlin\("multiplatform"\)|id\("org\.jetbrains\.kotlin\.multiplatform"\))[[:space:]]+version[[:space:]]+"([^"]+)".*/\2/p' "$root_build" | head -n 1)"
        if [[ -n "$root_direct_kotlin" && "$root_direct_kotlin" != "$REQUIRED_KOTLIN_VERSION" ]]; then
            echo "Error: root Kotlin pin '$root_direct_kotlin' conflicts with $REQUIRED_KOTLIN_VERSION." >&2
            exit 1
        fi
        if [[ -z "$root_direct_kotlin" && -z "$root_catalog_kotlin" ]] &&
            grep -Eq 'kotlin\("multiplatform"\)|id\("org\.jetbrains\.kotlin\.multiplatform"\)' "$root_build"; then
            echo "Error: gated mode cannot verify the root Kotlin plugin pin; use manual setup." >&2
            exit 1
        fi
    fi
    echo "KMP mode: gated (mixed or unknown target set)."
fi
if [[ -d "$PROJECT_PATH/buildSrc/src/main/kotlin/io/omp/mutation" ||
      -d "$PROJECT_PATH/buildSrc/src/test/kotlin/io/omp/mutation" ]]; then
    echo "Error: legacy io.omp.mutation sources found. Follow the schema 2 migration guide before installing ch.trancee.mutation." >&2
    exit 1
fi

if [[ "$PRINT_SNIPPET" == "1" ]]; then
    echo "Print-only install preview; no files will be changed."
    echo ""
    settings_file="$PROJECT_PATH/settings.gradle.kts"
    if [[ -f "$settings_file" ]] && grep -q "pluginManagement" "$settings_file"; then
        echo "settings.gradle.kts: no edit required"
    else
        echo "--- settings.gradle.kts"
        echo "+++ settings.gradle.kts"
        echo "@@"
        echo "pluginManagement {"
        echo "    repositories { mavenCentral(); gradlePluginPortal() }"
        echo "}"
    fi
    echo ""
    echo "--- $MODULE_PATH/build.gradle.kts"
    echo "+++ $MODULE_PATH/build.gradle.kts"
    if [[ "$GATED" == "1" ]]; then
        echo '+root plugins: kotlin("multiplatform") version "2.4.21" apply false; id("io.github.anschnapp.mutflow") version "1.7.1" apply false'
        echo '+if (mutation gate enabled) { pluginManager.apply("io.github.anschnapp.mutflow"); apply(from = rootProject.file(".mutation-testing/mutation-results.gradle.kts")) }'
        echo '+JVM-only wrappers: src/mutflowTest/kotlin'
    else
        if [[ "$CONVENTION_PLUGIN_KOTLIN" == "0" ]] && ! grep -q 'io.github.anschnapp.mutflow' "$build_file"; then
            echo "+    id(\"io.github.anschnapp.mutflow\") version \"1.7.1\""
        fi
        echo "+apply(from = rootProject.file(\".mutation-testing/mutation-results.gradle.kts\"))"
        if [[ "$IS_KMP" == "1" && "$CONVENTION_PLUGIN_KOTLIN" == "0" ]]; then
            echo "+mutflow { enabled = true }"
        elif [[ "$JUNIT4_MODE" == "1" ]]; then
            echo '+testImplementation("io.github.anschnapp.mutflow:mutflow-junit4:1.7.1")'
            echo "+extra[\"mutationTest.junitFramework\"] = \"junit4\""
        else
            echo '+testImplementation("org.junit.jupiter:junit-jupiter-api:6.1.3")'
            echo '+testImplementation("org.junit.platform:junit-platform-launcher:6.1.3")'
            echo "+tasks.withType<org.gradle.api.tasks.testing.Test>().configureEach { useJUnitPlatform() }"
            if [[ "$CONVENTION_PLUGIN_KOTLIN" == "0" ]]; then
                echo "+mutflow { enabled = true }"
            fi
        fi
    fi
    echo ""
    echo "Files copied:"
    echo "  .mutation-testing/"
    echo "  .omp/agents/ and .omp/skills/"
    echo "  .github/agents/ and .github/skills/"
    echo "  buildSrc/src/main/kotlin/ch/trancee/mutation/"
    if [[ "$ROBOLECTRIC_MODE" == "1" ]]; then
        echo "  $MODULE_PATH/src/test/kotlin/ch/trancee/mutation/robolectric/MutFlowRobolectricTestRunner.kt"
    fi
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
if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: Python 3.10 or newer is required by the bootstrap command." >&2
    exit 1
fi
echo "Checking and installing toolkit-managed files..."
manager_args=(--bootstrap "$PROJECT_PATH")
if [[ "$ROBOLECTRIC_MODE" == "1" ]]; then
    manager_args+=(--robolectric-module "${module_relative_path:-.}")
fi
python3 "$SCRIPT_DIR/manage-installation.py" "${manager_args[@]}" --dry-run
python3 "$SCRIPT_DIR/manage-installation.py" "${manager_args[@]}"

# --- Step 2: Configure settings.gradle.kts ---
echo ""
echo "Configuring settings.gradle.kts..."

settings_file="$PROJECT_PATH/settings.gradle.kts"
if [[ ! -f "$settings_file" && -f "$PROJECT_PATH/settings.gradle" ]]; then
    echo "  Existing Groovy settings.gradle — skipping Kotlin settings updates"
elif [[ ! -f "$settings_file" ]]; then
    if [[ "$IS_KMP" == "1" ]]; then
        root_name='rootProject.name = "my-kmp-app"'
    else
        root_name='rootProject.name = "my-jvm-project"'
    fi
    cat > "$settings_file" << EOF
pluginManagement {
    repositories {
        mavenCentral()
        gradlePluginPortal()
    }
}

$root_name
EOF
    echo "  Created settings.gradle.kts with pluginManagement"
else
    if grep -q "pluginManagement" "$settings_file"; then
        echo "  pluginManagement already present — skipping"
    else
        tmp=$(mktemp)
        cat > "$tmp" << 'EOF'
pluginManagement {
    repositories {
        mavenCentral()
        gradlePluginPortal()
    }
}

EOF
        cat "$settings_file" >> "$tmp"
        mv "$tmp" "$settings_file"
        echo "  Added pluginManagement block"
    fi
fi

# --- Step 3: Configure build.gradle.kts ---
echo ""
echo "Configuring module build.gradle.kts..."

build_file="$MODULE_DIR/build.gradle.kts"
if [[ ! -f "$build_file" ]]; then
    echo "  Error: build.gradle.kts not found for module '$MODULE_PATH' at '$MODULE_DIR'."
    exit 1
fi

# --- Add mutflow plugin ---
if [[ "$GATED" == "0" && "$CONVENTION_PLUGIN_KOTLIN" == "0" ]] && ! grep -q 'io.github.anschnapp.mutflow' "$build_file"; then
    if grep -q '^plugins {' "$build_file"; then
        perl -0pi -e 's/^plugins \{\n/$&    id("io.github.anschnapp.mutflow") version "1.7.1"\n/m' "$build_file"
        echo "  Added mutflow plugin"
    else
        {
            echo 'plugins {'
            echo '    id("io.github.anschnapp.mutflow") version "1.7.1"'
            echo '}'
            echo ''
            cat "$build_file"
        } > "$build_file.tmp"
        mv "$build_file.tmp" "$build_file"
        echo "  Added plugins block with mutflow"
    fi
fi

# --- Apply mutation-results script ---
if [[ "$GATED" == "0" ]] && ! grep -q 'mutation-results.gradle.kts' "$build_file"; then
    if grep -q '^}$' "$build_file"; then
        first_close=$(grep -n '^}$' "$build_file" | head -1 | cut -d: -f1)
        tmp=$(mktemp)
        awk -v line="$first_close" '
            NR == line {
                print
                print ""
                print "apply(from = rootProject.file(\".mutation-testing/mutation-results.gradle.kts\"))"
                next
            }
            { print }
        ' "$build_file" > "$tmp"
        mv "$tmp" "$build_file"
        echo "  Applied mutation-results.gradle.kts"
    fi
fi

# --- Add dependencies + mutflow config ---
if [[ "$GATED" == "1" ]]; then
    if [[ ! -f "$root_build" ]]; then
        printf 'plugins {\n}\n' > "$root_build"
    fi
    if ! grep -q 'io.github.anschnapp.mutflow' "$root_build"; then
        perl -0pi -e 's/^plugins \{\n/$&    id("io.github.anschnapp.mutflow") version "1.7.1" apply false\n/m' "$root_build"
    fi
    if [[ -z "$root_catalog_kotlin" ]] &&
        ! grep -Eq 'kotlin\("multiplatform"\)|org\.jetbrains\.kotlin\.multiplatform' "$root_build"; then
        perl -0pi -e 's/^plugins \{\n/$&    kotlin("multiplatform") version "2.4.21" apply false\n/m' "$root_build"
    fi
    if ! grep -q 'mutation-testing: gated-kmp' "$build_file"; then
        cat >> "$build_file" << 'EOF'

// mutation-testing: gated-kmp
val mutationTestingEnabled =
    providers.gradleProperty("mutflow").isPresent ||
        providers.gradleProperty("mutationTest.enabled").map(String::toBooleanStrict).getOrElse(false)
if (mutationTestingEnabled) {
    pluginManager.apply("io.github.anschnapp.mutflow")
    apply(from = rootProject.file(".mutation-testing/mutation-results.gradle.kts"))
    extensions.configure<io.github.anschnapp.mutflow.gradle.MutflowExtension> {
        // Add fully qualified production targets here.
    }
    extensions.configure<org.jetbrains.kotlin.gradle.dsl.KotlinMultiplatformExtension> {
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
EOF
        echo "  Added gated KMP mutation configuration"
    fi
elif [[ "$IS_KMP" == "1" ]]; then
    if [[ "$CONVENTION_PLUGIN_KOTLIN" == "0" ]] && ! grep -q '^mutflow {' "$build_file"; then
        cat >> "$build_file" << 'EOF'

mutflow {
    enabled = true
}
EOF
        echo "  Added mutflow KMP configuration (dedicated mutflow JVM test task)"
    fi
else
    if [[ "$JUNIT4_MODE" == "1" ]]; then
        if ! grep -q 'mutflow-junit4' "$build_file"; then
            if grep -q '^dependencies {' "$build_file"; then
                perl -0pi -e 's/^dependencies \{\n/$&    testImplementation("io.github.anschnapp.mutflow:mutflow-junit4:1.7.1")\n/m' "$build_file"
            else
                cat >> "$build_file" << 'EOF'

dependencies {
    testImplementation("io.github.anschnapp.mutflow:mutflow-junit4:1.7.1")
}
EOF
            fi
            echo "  Added MutFlow JUnit 4 runner"
        fi
        if ! grep -q 'mutationTest.junitFramework' "$build_file"; then
            cat >> "$build_file" << 'EOF'

extra["mutationTest.junitFramework"] = "junit4"
EOF
        fi
    else
        # For JVM, use JUnit 6 testImplementation
        if ! grep -q 'junit-jupiter-api' "$build_file"; then
            if grep -q '^dependencies {' "$build_file"; then
                perl -0pi -e 's/^dependencies \{\n/$&    testImplementation("org.junit.jupiter:junit-jupiter-api:6.1.3")\n    testImplementation("org.junit.platform:junit-platform-launcher:6.1.3")\n/m' "$build_file"
            else
                cat >> "$build_file" << 'EOF'

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter-api:6.1.3")
    testImplementation("org.junit.platform:junit-platform-launcher:6.1.3")
}
EOF
            fi
            echo "  Added JUnit 6 dependencies"
        fi
    fi
    if [[ "$CONVENTION_PLUGIN_KOTLIN" == "0" ]] && ! grep -q '^mutflow {' "$build_file"; then
        cat >> "$build_file" << 'EOF'

mutflow {
    enabled = true
}
EOF
        echo "  Added mutflow configuration"
    fi
fi

if [[ "$IS_KMP" == "0" && "$JUNIT4_MODE" == "0" ]] && ! grep -q 'useJUnitPlatform' "$build_file"; then
    cat >> "$build_file" << 'EOF'

tasks.withType<org.gradle.api.tasks.testing.Test>().configureEach {
    useJUnitPlatform()
}
EOF
    echo "  Enabled JUnit Platform"
fi

KOTLIN_VERSION="$REQUIRED_KOTLIN_VERSION"
echo "  Verified toolkit Kotlin $KOTLIN_VERSION baseline"

# --- Step 3b: The manager synchronized typed results sources into buildSrc ---
echo ""
echo "Typed mutation-results sources are installed in buildSrc/"

# --- Step 4: Summary ---
echo ""
echo "✅ Bootstrap complete!"
echo "Installed paths:"
echo "  $PROJECT_PATH/.mutation-testing/ — shared payload and manifest"
echo "  $PROJECT_PATH/.omp/agents/ and .omp/skills/ — OMP-native adapter"
echo "  $PROJECT_PATH/.github/agents/ and .github/skills/ — Copilot-native adapter"
echo "  $PROJECT_PATH/buildSrc/ — generated typed results module"
echo ""
echo "Next steps:"
if [[ "$MODULE_PATH" != ":" ]]; then
    echo "  1. Run: /mutation-testing $PROJECT_PATH --module $MODULE_PATH"
else
    echo "  1. Run: /mutation-testing $PROJECT_PATH"
fi
if [[ "$GATED" == "1" ]]; then
    echo "     The saboteur agent will configure FQN targets and JVM-only wrapper tests"
    echo "     Enable mutation testing with -Pmutflow"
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
echo "  2. test-executor runs: gradle $gradle_task"
echo "  3. test-auditor parses results and reports score"
echo "  4. test-refactor-specialist proposes boundary tests for survivors"
echo "  5. Copilot CLI: restart or run /skills reload, then use /mutation-testing"
echo ""
echo "Or run directly: cd $PROJECT_PATH && gradle $gradle_task"
