#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
bootstrap_command="$repo_root/bootstrap.sh"
tmp_root="$(mktemp -d "${TMPDIR:-/tmp}/omp-copilot-bootstrap.XXXXXX")"
trap 'rm -rf "$tmp_root"' EXIT

write_minimal_project() {
  local project="$1"
  mkdir -p "$project"
  cat > "$project/build.gradle.kts" <<'EOF'
plugins {
    kotlin("jvm") version "2.5.0"
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(kotlin("test"))
}
EOF
}

assert_file() {
  if [[ ! -f "$1" ]]; then
    echo "Expected bootstrap to install $1" >&2
    exit 1
  fi
}

hash_file() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum < "$1" | cut -d ' ' -f 1
  else
    shasum -a 256 < "$1" | cut -d ' ' -f 1
  fi
}

# Lists every path in a tree with its type and content hash. Optional arguments
# exclude installer-managed payload paths when only Gradle edits are compared.
snapshot_tree() {
  local root="$1" path excluded
  shift
  (
    cd "$root"
    find . -print | LC_ALL=C sort | while IFS= read -r path; do
      for excluded in "$@"; do
        case "$path" in
          "./$excluded" | "./$excluded"/*) continue 2 ;;
        esac
      done
      if [[ -L "$path" ]]; then
        printf 'L %s -> %s\n' "$path" "$(readlink "$path")"
      elif [[ -f "$path" ]]; then
        printf 'F %s %s\n' "$path" "$(hash_file "$path")"
      else
        printf 'D %s\n' "$path"
      fi
    done
  )
}

managed_paths=(.mutation-testing .omp .github AGENTS.md)

# Previews an install and proves the preview wrote nothing. Then installs and proves
# that applying the previewed diff to the original tree reproduces every Gradle edit.
preview_then_install() {
  local project="$1" label="$2"
  shift 2
  local original="$tmp_root/$label-original"
  snapshot_tree "$project" > "$tmp_root/$label-before.tree"
  if ! "$bootstrap_command" install "$project" "$@" --print-snippet >"$tmp_root/$label-preview.log" 2>&1; then
    cat "$tmp_root/$label-preview.log" >&2
    exit 1
  fi
  snapshot_tree "$project" > "$tmp_root/$label-after-preview.tree"
  if ! cmp -s "$tmp_root/$label-before.tree" "$tmp_root/$label-after-preview.tree"; then
    echo "--print-snippet changed the $label tree:" >&2
    diff "$tmp_root/$label-before.tree" "$tmp_root/$label-after-preview.tree" >&2 || true
    exit 1
  fi
  grep -Fq 'DRY RUN: no target files were changed' "$tmp_root/$label-preview.log"
  sed -n '/^--- BEGIN GRADLE EDITS ---$/,/^--- END GRADLE EDITS ---$/p' "$tmp_root/$label-preview.log" |
    sed '1d;$d' > "$tmp_root/$label-preview.diff"
  [[ -s "$tmp_root/$label-preview.diff" ]]
  cp -R "$project" "$original"
  if ! "$bootstrap_command" install "$project" "$@" >"$tmp_root/$label-install.log" 2>&1; then
    cat "$tmp_root/$label-install.log" >&2
    exit 1
  fi
  patch -s -p1 -d "$original" < "$tmp_root/$label-preview.diff"
  snapshot_tree "$original" "${managed_paths[@]}" > "$tmp_root/$label-expected.tree"
  snapshot_tree "$project" "${managed_paths[@]}" > "$tmp_root/$label-installed.tree"
  if ! cmp -s "$tmp_root/$label-expected.tree" "$tmp_root/$label-installed.tree"; then
    echo "--print-snippet output differs from the $label install:" >&2
    diff "$tmp_root/$label-expected.tree" "$tmp_root/$label-installed.tree" >&2 || true
    exit 1
  fi
}

# Runs an install that must fail and proves that the whole tree is unchanged.
expect_refusal() {
  local project="$1" label="$2"
  shift 2
  snapshot_tree "$project" > "$tmp_root/$label-before.tree"
  if "$bootstrap_command" install "$project" "$@" >"$tmp_root/$label.log" 2>&1; then
    echo "Expected bootstrap to refuse $label." >&2
    exit 1
  fi
  snapshot_tree "$project" > "$tmp_root/$label-after.tree"
  cmp "$tmp_root/$label-before.tree" "$tmp_root/$label-after.tree"
}

project="$tmp_root/project"
write_minimal_project "$project"

if ! "$bootstrap_command" install "$project" >"$tmp_root/install.log" 2>&1; then
  cat "$tmp_root/install.log" >&2
  exit 1
fi

assert_file "$project/.omp/skills/mutation-testing/SKILL.md"
assert_file "$project/.omp/skills/mutation-testing/agents/openai.yaml"
assert_file "$project/.mutation-testing/mutation-results-src/main/kotlin/ch/trancee/mutation/MutationResultsSummary.kt"
assert_file "$project/.github/skills/mutation-testing/SKILL.md"
assert_file "$project/.mutation-testing/AGENT-USAGE.md"
assert_file "$project/.mutation-testing/mutation-results.gradle.kts"
assert_file "$project/.mutation-testing/manifest.json"
assert_file "$project/.mutation-testing/mutation-results-src/settings.gradle.kts"
if [[ -e "$project/buildSrc" ]]; then
  echo "Install generated buildSrc; the typed results module must stay an included build." >&2
  exit 1
fi
[[ "$(grep -Fxc 'includeBuild(".mutation-testing/mutation-results-src")' "$project/settings.gradle.kts")" == "1" ]]
cmp "$repo_root/.mutation-testing/AGENT-USAGE.md" "$project/.mutation-testing/AGENT-USAGE.md"
cmp "$repo_root/.omp/skills/mutation-testing/SKILL.md" \
  "$project/.omp/skills/mutation-testing/SKILL.md"
cmp "$repo_root/.omp/skills/mutation-testing/agents/openai.yaml" \
  "$project/.omp/skills/mutation-testing/agents/openai.yaml"
grep -Fq '.mutation-testing/AGENT-USAGE.md' "$project/AGENTS.md"
cp "$project/AGENTS.md" "$tmp_root/installed-AGENTS.md"
"$bootstrap_command" install "$project" >"$tmp_root/reinstall.log" 2>&1
cmp "$tmp_root/installed-AGENTS.md" "$project/AGENTS.md"
cmp "$repo_root/.github/skills/mutation-testing/SKILL.md" \
  "$project/.github/skills/mutation-testing/SKILL.md"
grep -Fq 'name: mutation-testing' "$project/.omp/skills/mutation-testing/SKILL.md"
grep -Fq 'name: mutation-testing' "$project/.github/skills/mutation-testing/SKILL.md"
grep -Fq '/mutation-testing' "$project/.omp/skills/mutation-testing/SKILL.md"
grep -Fq '/mutation-testing' "$project/.github/skills/mutation-testing/SKILL.md"
grep -Fq 'display_name: "Mutation Testing"' \
  "$project/.omp/skills/mutation-testing/agents/openai.yaml"
grep -Fq 'Run: /mutation-testing' "$tmp_root/install.log"
for agent in \
  mutation-testing-reviewer \
  mutation-testing-saboteur \
  mutation-testing-executor \
  mutation-testing-auditor \
  mutation-testing-refactor-specialist; do
  assert_file "$project/.github/agents/$agent.agent.md"
  cmp "$repo_root/.github/agents/$agent.agent.md" \
    "$project/.github/agents/$agent.agent.md"
done

invalid_module_project="$tmp_root/invalid-module-project"
write_minimal_project "$invalid_module_project"
cp "$invalid_module_project/build.gradle.kts" "$tmp_root/invalid-module-build.gradle.kts"
if "$bootstrap_command" install "$invalid_module_project" --module ":../outside" >"$tmp_root/invalid-module.log" 2>&1; then
  echo "Expected bootstrap to reject a module path that escapes the project root." >&2
  exit 1
fi
cmp "$tmp_root/invalid-module-build.gradle.kts" "$invalid_module_project/build.gradle.kts"
[[ ! -e "$invalid_module_project/.mutation-testing" ]]
[[ ! -e "$invalid_module_project/.omp" ]]

module_project="$tmp_root/module-project"
mkdir -p "$module_project/service"
printf '%s\n' 'plugins {' '}' > "$module_project/build.gradle.kts"
printf '%s\n' 'rootProject.name = "module-project"' 'include(":service")' > \
  "$module_project/settings.gradle.kts"
write_minimal_project "$module_project/service"
cp "$module_project/build.gradle.kts" "$tmp_root/module-root-build.gradle.kts"
"$bootstrap_command" install "$module_project" --module :service >"$tmp_root/module-project.log" 2>&1
cmp "$tmp_root/module-root-build.gradle.kts" "$module_project/build.gradle.kts"
grep -Fq 'id("io.github.anschnapp.mutflow") version "1.10.0"' \
  "$module_project/service/build.gradle.kts"
grep -Fq 'Run: /mutation-testing' "$tmp_root/module-project.log"
grep -Fq 'gradle :service:mutationResults' "$tmp_root/module-project.log"

layout_project="$tmp_root/layout-project"
mkdir -p "$layout_project"
cat > "$layout_project/build.gradle.kts" <<'EOF'
buildscript {
    repositories { mavenCentral() } // }
}

/* plugins { kotlin("multiplatform") } */
plugins { kotlin("jvm") version "2.5.0" }

val marker = "}"
EOF
"$bootstrap_command" install "$layout_project" >"$tmp_root/layout-project.log" 2>&1
expected_layout_head='buildscript {
    repositories { mavenCentral() } // }
}

/* plugins { kotlin("multiplatform") } */
plugins {
    id("io.github.anschnapp.mutflow") version "1.10.0"
    kotlin("jvm") version "2.5.0"
}

apply(from = rootProject.file(".mutation-testing/mutation-results.gradle.kts"))

val marker = "}"'
if [[ "$(head -n 13 "$layout_project/build.gradle.kts")" != "$expected_layout_head" ]]; then
  echo "Bootstrap did not edit the one-line plugins block after buildscript as expected:" >&2
  cat "$layout_project/build.gradle.kts" >&2
  exit 1
fi
grep -Fq 'testImplementation("org.junit.jupiter:junit-jupiter-api:6.1.3")' "$layout_project/build.gradle.kts"

nested_project="$tmp_root/nested-plugins-project"
mkdir -p "$nested_project"
printf '%s\n' 'allprojects {' '    plugins {' '        kotlin("jvm") version "2.5.0"' '    }' '}' > \
  "$nested_project/build.gradle.kts"
cp "$nested_project/build.gradle.kts" "$tmp_root/nested-build.gradle.kts"
if "$bootstrap_command" install "$nested_project" --kotlin-version 2.5.0 >"$tmp_root/nested.log" 2>&1; then
  echo "Expected bootstrap to reject a build without a top-level plugins block." >&2
  exit 1
fi
grep -Fq 'requires a top-level plugins block' "$tmp_root/nested.log"
cmp "$tmp_root/nested-build.gradle.kts" "$nested_project/build.gradle.kts"
[[ ! -e "$nested_project/.mutation-testing" ]]

conflict_project="$tmp_root/conflict-project"
write_minimal_project "$conflict_project"
mkdir -p "$conflict_project/.github/agents"
printf '%s\n' 'user-owned agent profile' > \
  "$conflict_project/.github/agents/mutation-testing-reviewer.agent.md"
cp "$conflict_project/.github/agents/mutation-testing-reviewer.agent.md" \
  "$tmp_root/conflict-agent.agent.md"
cp "$conflict_project/build.gradle.kts" "$tmp_root/conflict-build.gradle.kts"

if "$bootstrap_command" install "$conflict_project" >"$tmp_root/conflict.log" 2>&1; then
  echo "Expected bootstrap to refuse an existing Copilot agent profile." >&2
  exit 1
fi

if [[ -e "$conflict_project/.omp" || -e "$conflict_project/.mutation-testing" ]]; then
  echo "Bootstrap changed the project before reporting a profile conflict." >&2
  exit 1
fi

cmp "$tmp_root/conflict-agent.agent.md" \
  "$conflict_project/.github/agents/mutation-testing-reviewer.agent.md"
cmp "$tmp_root/conflict-build.gradle.kts" "$conflict_project/build.gradle.kts"

owned_project="$tmp_root/owned-agents"
write_minimal_project "$owned_project"
printf 'User-owned policy without final newline' > "$owned_project/AGENTS.md"
"$bootstrap_command" install "$owned_project" >"$tmp_root/owned.log" 2>&1
grep -Fxq 'User-owned policy without final newline' "$owned_project/AGENTS.md"
grep -Fq '.mutation-testing/AGENT-USAGE.md' "$owned_project/AGENTS.md"

cp "$owned_project/AGENTS.md" "$tmp_root/preserved-policy"
for kind in symlink-agents directory-agents symlink-omp; do
  rejected="$tmp_root/$kind"
  write_minimal_project "$rejected"
  cp "$rejected/build.gradle.kts" "$tmp_root/$kind-build"
  case "$kind" in
    symlink-agents)
      ln -s "$owned_project/AGENTS.md" "$rejected/AGENTS.md"
      ;;
    directory-agents)
      mkdir -p "$rejected/AGENTS.md"
      ;;
    symlink-omp)
      ln -s "$owned_project/.omp" "$rejected/.omp"
      ;;
  esac
  if "$bootstrap_command" install "$rejected" >"$tmp_root/$kind.log" 2>&1; then
    echo "Expected bootstrap to reject $kind." >&2
    exit 1
  fi
  cmp "$tmp_root/$kind-build" "$rejected/build.gradle.kts"
  [[ ! -e "$rejected/.github" ]]
done
cmp "$tmp_root/preserved-policy" "$owned_project/AGENTS.md"

convention_project="$tmp_root/convention-project"
mkdir -p "$convention_project/core" "$convention_project/build-logic/gradle"
cat > "$convention_project/settings.gradle.kts" <<'EOF'
pluginManagement { repositories { gradlePluginPortal(); mavenCentral() } }
includeBuild("build-logic")
rootProject.name = "convention-project"
include(":core")
EOF
cat > "$convention_project/build-logic/settings.gradle.kts" <<'EOF'
dependencyResolutionManagement {
    repositories { gradlePluginPortal(); mavenCentral() }
}
EOF
cat > "$convention_project/build-logic/gradle/libs.versions.toml" <<'EOF'
[versions]
kotlin = "2.5.0"
EOF
cat > "$convention_project/build-logic/build.gradle.kts" <<'EOF'
plugins { `kotlin-dsl` }
repositories { gradlePluginPortal(); mavenCentral() }
dependencies { implementation("org.jetbrains.kotlin:kotlin-gradle-plugin:2.5.0") }
EOF
cat > "$convention_project/core/build.gradle.kts" <<'EOF'
plugins {
    id("fixture.kmp-library")
}
EOF
snapshot_tree "$convention_project" > "$tmp_root/convention-tree-before"
if ! "$bootstrap_command" install "$convention_project" --kmp --module :core --print-snippet \
    >"$tmp_root/convention-snippet.log" 2>&1; then
    cat "$tmp_root/convention-snippet.log" >&2
    exit 1
fi
grep -Fq 'Resolved Kotlin plugin pin: 2.5.0 (source: included-build catalog build-logic/gradle/libs.versions.toml)' \
    "$tmp_root/convention-snippet.log"
grep -Fq 'module plugins block will be preserved' "$tmp_root/convention-snippet.log"
grep -Fxq '+// mutation-testing: gated-kmp' "$tmp_root/convention-snippet.log"
snapshot_tree "$convention_project" > "$tmp_root/convention-tree-after"
cmp "$tmp_root/convention-tree-before" "$tmp_root/convention-tree-after"
if ! "$bootstrap_command" install "$convention_project" --kmp --module :core \
    --kotlin-version 2.5.0 --print-snippet >"$tmp_root/convention-override.log" 2>&1; then
    cat "$tmp_root/convention-override.log" >&2
    exit 1
fi
grep -Fq 'Resolved Kotlin plugin pin: 2.5.0 (source: --kotlin-version)' \
    "$tmp_root/convention-override.log"

preview_then_install "$convention_project" convention --kmp --module :core
grep -Fq 'module plugins block will be preserved' "$tmp_root/convention-install.log"
grep -Eq '^Or run directly: cd .+ && gradle -Pmutflow :core:mutationResults$' "$tmp_root/convention-install.log"
if grep -Fq 'id("io.github.anschnapp.mutflow")' "$convention_project/core/build.gradle.kts"; then
    echo "Convention module plugins block was edited." >&2
    exit 1
fi
grep -Fq 'mutation-testing: gated-kmp' "$convention_project/core/build.gradle.kts"
grep -Fq 'id("io.github.anschnapp.mutflow") version "1.10.0" apply false' \
    "$convention_project/build.gradle.kts"
cp "$convention_project/core/build.gradle.kts" "$tmp_root/convention-installed-core"
cp "$convention_project/build.gradle.kts" "$tmp_root/convention-installed-root"
"$bootstrap_command" install "$convention_project" --kmp --module :core \
    >"$tmp_root/convention-reinstall.log" 2>&1
cmp "$tmp_root/convention-installed-core" "$convention_project/core/build.gradle.kts"
cmp "$tmp_root/convention-installed-root" "$convention_project/build.gradle.kts"

# A root catalog shared with build-logic receives the MutFlow and Kotlin plugin pins.
write_catalog_convention_project() {
  local project="$1"
  mkdir -p "$project/core" "$project/build-logic" "$project/gradle"
  cat > "$project/settings.gradle.kts" <<'EOF'
pluginManagement {
    includeBuild("build-logic")
    repositories { gradlePluginPortal(); mavenCentral() }
}
rootProject.name = "catalog-convention"
include(":core")
EOF
  cat > "$project/build-logic/settings.gradle.kts" <<'EOF'
dependencyResolutionManagement {
    versionCatalogs {
        create("libs") { from(files("../gradle/libs.versions.toml")) }
    }
}
EOF
  cat > "$project/build.gradle.kts" <<'EOF'
plugins {
    id("fixture.root")
}
EOF
  cat > "$project/core/build.gradle.kts" <<'EOF'
plugins {
    id("fixture.kmp-library")
}
EOF
}
catalog_convention="$tmp_root/catalog-convention"
write_catalog_convention_project "$catalog_convention"
cat > "$catalog_convention/gradle/libs.versions.toml" <<'EOF'
# Shared with build-logic.
[versions]
kotlin = "2.5.0" # compiler

[libraries]
kotlin-gradle-plugin = { module = "org.jetbrains.kotlin:kotlin-gradle-plugin", version.ref = "kotlin" }

[plugins]
cucumber = { id = "fixture.cucumber", version = "1.0.0" }
EOF
preview_then_install "$catalog_convention" catalog-convention --kmp --module :core
cat > "$tmp_root/catalog-convention-expected.toml" <<'EOF'
# Shared with build-logic.
[versions]
kotlin = "2.5.0" # compiler
mutflow = "1.10.0"

[libraries]
kotlin-gradle-plugin = { module = "org.jetbrains.kotlin:kotlin-gradle-plugin", version.ref = "kotlin" }

[plugins]
cucumber = { id = "fixture.cucumber", version = "1.0.0" }
mutflow = { id = "io.github.anschnapp.mutflow", version.ref = "mutflow" }
kotlin-multiplatform = { id = "org.jetbrains.kotlin.multiplatform", version.ref = "kotlin" }
EOF
cmp "$tmp_root/catalog-convention-expected.toml" "$catalog_convention/gradle/libs.versions.toml"
cat > "$tmp_root/catalog-convention-expected-root" <<'EOF'
plugins {
    alias(libs.plugins.kotlin.multiplatform) apply false
    alias(libs.plugins.mutflow) apply false
    id("fixture.root")
}
EOF
cmp "$tmp_root/catalog-convention-expected-root" "$catalog_convention/build.gradle.kts"
grep -Fq 'Added MutFlow entries to gradle/libs.versions.toml' "$tmp_root/catalog-convention-install.log"
cp "$catalog_convention/core/build.gradle.kts" "$tmp_root/catalog-convention-installed-core"
"$bootstrap_command" install "$catalog_convention" --kmp --module :core \
    >"$tmp_root/catalog-convention-reinstall.log" 2>&1
cmp "$tmp_root/catalog-convention-expected.toml" "$catalog_convention/gradle/libs.versions.toml"
cmp "$tmp_root/catalog-convention-expected-root" "$catalog_convention/build.gradle.kts"
cmp "$tmp_root/catalog-convention-installed-core" "$catalog_convention/core/build.gradle.kts"

catalog_reuse="$tmp_root/catalog-reuse"
write_catalog_convention_project "$catalog_reuse"
cat > "$catalog_reuse/gradle/libs.versions.toml" <<'EOF'
[versions]
kotlin = "2.5.0"

[plugins]
mutation = { id = "io.github.anschnapp.mutflow", version = "1.10.0" }
kmp = { id = "org.jetbrains.kotlin.multiplatform", version.ref = "kotlin" }
EOF
cp "$catalog_reuse/gradle/libs.versions.toml" "$tmp_root/catalog-reuse.toml"
preview_then_install "$catalog_reuse" catalog-reuse --kmp --module :core
cmp "$tmp_root/catalog-reuse.toml" "$catalog_reuse/gradle/libs.versions.toml"
grep -Fxq '    alias(libs.plugins.mutation) apply false' "$catalog_reuse/build.gradle.kts"
grep -Fxq '    alias(libs.plugins.kmp) apply false' "$catalog_reuse/build.gradle.kts"

for conflict in 'mutflow = "1.9.0"' 'kotlin = "2.4.21"'; do
  catalog_conflict="$tmp_root/catalog-conflict"
  rm -rf "$catalog_conflict"
  write_catalog_convention_project "$catalog_conflict"
  printf '%s\n' '[versions]' "$conflict" > "$catalog_conflict/gradle/libs.versions.toml"
  # The included-build catalog resolves Kotlin, so pass the override to reach the catalog edit.
  expect_refusal "$catalog_conflict" catalog-conflict --kmp --module :core --kotlin-version 2.5.0
  grep -Fq "Unsupported version catalog: catalog version '${conflict%% *}'" "$tmp_root/catalog-conflict.log"
  grep -Fq 'to gradle/libs.versions.toml; use manual setup. No files were changed.' "$tmp_root/catalog-conflict.log"
done

custom_catalogs="$tmp_root/custom-catalogs"
write_catalog_convention_project "$custom_catalogs"
printf '%s\n' '[versions]' 'kotlin = "2.5.0"' > "$custom_catalogs/gradle/libs.versions.toml"
cat >> "$custom_catalogs/settings.gradle.kts" <<'EOF'
dependencyResolutionManagement {
    versionCatalogs { create("tools") { from(files("gradle/tools.versions.toml")) } }
}
EOF
cp "$custom_catalogs/gradle/libs.versions.toml" "$tmp_root/custom-catalogs.toml"
preview_then_install "$custom_catalogs" custom-catalogs --kmp --module :core
cmp "$tmp_root/custom-catalogs.toml" "$custom_catalogs/gradle/libs.versions.toml"
grep -Fq 'id("io.github.anschnapp.mutflow") version "1.10.0" apply false' "$custom_catalogs/build.gradle.kts"

catalog_junit4="$tmp_root/catalog-junit4"
mkdir -p "$catalog_junit4/gradle"
cat > "$catalog_junit4/build.gradle.kts" <<'EOF'
plugins {
    alias(libs.plugins.kotlin.jvm)
}

dependencies {
    testImplementation(libs.junit)
}
EOF
cat > "$catalog_junit4/gradle/libs.versions.toml" <<'EOF'
[versions]
kotlin = "2.5.0"

[libraries]
junit = "junit:junit:4.13.2"

[plugins]
kotlin-jvm = { id = "org.jetbrains.kotlin.jvm", version.ref = "kotlin" }
EOF
preview_then_install "$catalog_junit4" catalog-junit4 --junit4
cat > "$tmp_root/catalog-junit4-expected.toml" <<'EOF'
[versions]
kotlin = "2.5.0"
mutflow = "1.10.0"

[libraries]
junit = "junit:junit:4.13.2"
mutflow-junit4 = { module = "io.github.anschnapp.mutflow:mutflow-junit4", version.ref = "mutflow" }

[plugins]
kotlin-jvm = { id = "org.jetbrains.kotlin.jvm", version.ref = "kotlin" }
mutflow = { id = "io.github.anschnapp.mutflow", version.ref = "mutflow" }
EOF
cmp "$tmp_root/catalog-junit4-expected.toml" "$catalog_junit4/gradle/libs.versions.toml"
grep -Fxq '    alias(libs.plugins.mutflow)' "$catalog_junit4/build.gradle.kts"
grep -Fxq '    testImplementation(libs.mutflow.junit4)' "$catalog_junit4/build.gradle.kts"
if grep -Fq '1.10.0' "$catalog_junit4/build.gradle.kts"; then
    echo "Catalog install wrote a literal MutFlow version into the module." >&2
    exit 1
fi
cp "$catalog_junit4/build.gradle.kts" "$tmp_root/catalog-junit4-installed"
"$bootstrap_command" install "$catalog_junit4" --junit4 >"$tmp_root/catalog-junit4-reinstall.log" 2>&1
cmp "$tmp_root/catalog-junit4-installed" "$catalog_junit4/build.gradle.kts"
cmp "$tmp_root/catalog-junit4-expected.toml" "$catalog_junit4/gradle/libs.versions.toml"

if "$bootstrap_command" install "$tmp_root/project" --gated >"$tmp_root/invalid-gated.log" 2>&1; then
    echo "Expected --gated without --kmp to fail." >&2
    exit 1
fi
grep -Fq -- '--gated requires --kmp' "$tmp_root/invalid-gated.log"

gated_root="$tmp_root/gated-root"
mkdir -p "$gated_root"
cat > "$gated_root/build.gradle.kts" <<'EOF'
plugins {
    kotlin("multiplatform") version "2.5.0"
}
kotlin { jvm() }
EOF
"$bootstrap_command" install "$gated_root" --kmp --print-snippet >"$tmp_root/direct-preview.log" 2>&1
if grep -Fq 'KMP mode: gated' "$tmp_root/direct-preview.log"; then
    echo "Expected a recognized JVM-only project to use direct mode." >&2
    exit 1
fi
"$bootstrap_command" install "$gated_root" --kmp --gated --print-snippet >"$tmp_root/gated-preview.log" 2>&1
grep -Fxq '+// mutation-testing: gated-kmp' "$tmp_root/gated-preview.log"
"$bootstrap_command" install "$gated_root" --kmp --gated >"$tmp_root/gated-root.log" 2>&1
grep -Fq 'mutation-testing: gated-kmp' "$gated_root/build.gradle.kts"
grep -Eq '^Or run directly: cd .+ && gradle -Pmutflow mutationResults$' "$tmp_root/gated-root.log"
cp "$gated_root/build.gradle.kts" "$tmp_root/gated-root-installed"
printf '#!/bin/sh\n' > "$gated_root/gradlew" && chmod +x "$gated_root/gradlew"
"$bootstrap_command" install "$gated_root" --kmp --gated >"$tmp_root/gated-root-reinstall.log" 2>&1
grep -Eq '^Or run directly: cd .+ && \./gradlew -Pmutflow mutationResults$' "$tmp_root/gated-root-reinstall.log"
rm "$gated_root/gradlew"
cmp "$tmp_root/gated-root-installed" "$gated_root/build.gradle.kts"
python3 - "$gated_root/build.gradle.kts" "$repo_root/docs/how-to/manual-setup.md" <<'PY'
import sys
from pathlib import Path

build = Path(sys.argv[1]).read_text()
start = build.index("val mutationTestingEnabled =")
predicate = build[start:build.index("if (mutationTestingEnabled)", start)]
assert "isPresent" not in predicate and 'ignoreCase = true' in predicate, predicate
assert predicate in Path(sys.argv[2]).read_text(), "manual-setup.md predicate differs from the installer"
legacy = (
    "val mutationTestingEnabled =\n"
    '    providers.gradleProperty("mutflow").isPresent ||\n'
    '        providers.gradleProperty("mutationTest.enabled").map(String::toBooleanStrict).getOrElse(false)\n'
)
Path(sys.argv[1]).write_text(build.replace(predicate, legacy))
PY
cp "$gated_root/build.gradle.kts" "$tmp_root/gated-legacy-before"
"$bootstrap_command" install "$gated_root" --kmp --gated --print-snippet >"$tmp_root/gated-legacy-preview.log" 2>&1
grep -Fxq -- '-    providers.gradleProperty("mutflow").isPresent ||' "$tmp_root/gated-legacy-preview.log"
grep -Fxq -- '+    providers.gradleProperty("mutflow").map { it.isEmpty() || it.equals("true", ignoreCase = true) }' \
    "$tmp_root/gated-legacy-preview.log"
cmp "$tmp_root/gated-legacy-before" "$gated_root/build.gradle.kts"
"$bootstrap_command" install "$gated_root" --kmp --gated >"$tmp_root/gated-legacy.log" 2>&1
grep -Fq 'Updated the gated KMP predicate' "$tmp_root/gated-legacy.log"
cmp "$tmp_root/gated-root-installed" "$gated_root/build.gradle.kts"
perl -0pi -e 's/providers\.gradleProperty\("mutflow"\)\.map \{[^\n]*\n\s*\.getOrElse\(false\)/providers.gradleProperty("mutflow").isPresent/' \
    "$gated_root/build.gradle.kts"
cp "$gated_root/build.gradle.kts" "$tmp_root/gated-edited-legacy"
if "$bootstrap_command" install "$gated_root" --kmp --gated >"$tmp_root/gated-edited-legacy.log" 2>&1; then
    echo "Expected an edited legacy gate predicate to stop the installer." >&2
    exit 1
fi
grep -Fq 'gated-kmp predicate' "$tmp_root/gated-edited-legacy.log"
cmp "$tmp_root/gated-edited-legacy" "$gated_root/build.gradle.kts"
cp "$tmp_root/gated-root-installed" "$gated_root/build.gradle.kts"

# Blocks from installs before commonDependencies, the hierarchy template, or the MutationScope exclude are upgraded in place.
python3 - "$gated_root/build.gradle.kts" "$tmp_root" <<'PY'
import sys
from pathlib import Path

build_file, temporary = Path(sys.argv[1]), Path(sys.argv[2])
installed = build_file.read_text()
common_dependencies = (
    "        // Keep MutFlow out of commonMain, commonTest and non-JVM dependency resolution.\n"
    "        commonDependencies.set(false)\n"
)
hierarchy_template = (
    "        // MutFlow 1.10.0 adds dependsOn edges that turn off the implicit default hierarchy\n"
    "        // (anschnapp/mutflow#56). Delete the next line if this module configures its own hierarchy.\n"
    "        applyDefaultHierarchyTemplate()\n"
)
jvm_test_exclude = (
    "        // Gated runs compile the MutationScope typealias instead: from src/mutflowTest/kotlin,\n"
    "        // or generated in the aggregate module.\n"
    "        sourceSets.matching { it.name == \"jvmTest\" }.configureEach {\n"
    "            kotlin.exclude(\"**/MutationScope.jvm.kt\")\n"
    "        }\n"
)
for snippet in (common_dependencies, hierarchy_template, jvm_test_exclude):
    assert installed.count(snippet) == 1, installed
without_exclude = installed.replace(jvm_test_exclude, "")
earlier = without_exclude.replace(common_dependencies, "").replace(hierarchy_template, "")
(temporary / "gated-earlier-block").write_text(earlier)
(temporary / "gated-without-exclude").write_text(without_exclude)
(temporary / "gated-edited-kotlin-anchor").write_text(
    without_exclude.replace(
        "extensions.configure<org.jetbrains.kotlin.gradle.dsl.KotlinMultiplatformExtension> {",
        "configure<org.jetbrains.kotlin.gradle.dsl.KotlinMultiplatformExtension> {",
    )
)
(temporary / "gated-template-deleted").write_text(installed.replace("        applyDefaultHierarchyTemplate()\n", ""))
(temporary / "gated-edited-block").write_text(
    earlier.replace("extensions.configure<io.github.anschnapp.mutflow.gradle.MutflowExtension> {", "configure<io.github.anschnapp.mutflow.gradle.MutflowExtension> {")
)
PY
cp "$tmp_root/gated-earlier-block" "$gated_root/build.gradle.kts"
"$bootstrap_command" install "$gated_root" --kmp --gated --print-snippet >"$tmp_root/gated-upgrade-preview.log" 2>&1
grep -Fxq '+        commonDependencies.set(false)' "$tmp_root/gated-upgrade-preview.log"
grep -Fxq '+        applyDefaultHierarchyTemplate()' "$tmp_root/gated-upgrade-preview.log"
grep -Fxq '+            kotlin.exclude("**/MutationScope.jvm.kt")' "$tmp_root/gated-upgrade-preview.log"
cmp "$tmp_root/gated-earlier-block" "$gated_root/build.gradle.kts"
"$bootstrap_command" install "$gated_root" --kmp --gated >"$tmp_root/gated-upgrade.log" 2>&1
grep -Fq 'Set commonDependencies = false in the gated KMP block' "$tmp_root/gated-upgrade.log"
grep -Fq 'Applied the default Kotlin hierarchy template in the gated KMP block' "$tmp_root/gated-upgrade.log"
grep -Fq 'Excluded the MutationScope JVM passthrough from gated jvmTest compilations' "$tmp_root/gated-upgrade.log"
cmp "$tmp_root/gated-root-installed" "$gated_root/build.gradle.kts"
cp "$tmp_root/gated-without-exclude" "$gated_root/build.gradle.kts"
"$bootstrap_command" install "$gated_root" --kmp --gated >"$tmp_root/gated-exclude-upgrade.log" 2>&1
grep -Fq 'Excluded the MutationScope JVM passthrough from gated jvmTest compilations' "$tmp_root/gated-exclude-upgrade.log"
if grep -Fq 'Applied the default Kotlin hierarchy template' "$tmp_root/gated-exclude-upgrade.log"; then
    echo "Expected the exclude upgrade to leave the existing hierarchy template alone." >&2
    exit 1
fi
cmp "$tmp_root/gated-root-installed" "$gated_root/build.gradle.kts"
cp "$tmp_root/gated-template-deleted" "$gated_root/build.gradle.kts"
"$bootstrap_command" install "$gated_root" --kmp --gated >"$tmp_root/gated-template-deleted.log" 2>&1
cmp "$tmp_root/gated-template-deleted" "$gated_root/build.gradle.kts"
cp "$tmp_root/gated-edited-block" "$gated_root/build.gradle.kts"
if "$bootstrap_command" install "$gated_root" --kmp --gated >"$tmp_root/gated-edited-block.log" 2>&1; then
    echo "Expected an edited gated-kmp block without commonDependencies to stop the installer." >&2
    exit 1
fi
grep -Fq 'add commonDependencies.set(false) manually' "$tmp_root/gated-edited-block.log"
cmp "$tmp_root/gated-edited-block" "$gated_root/build.gradle.kts"
cp "$tmp_root/gated-edited-kotlin-anchor" "$gated_root/build.gradle.kts"
if "$bootstrap_command" install "$gated_root" --kmp --gated >"$tmp_root/gated-edited-kotlin-anchor.log" 2>&1; then
    echo "Expected an edited gated-kmp block without the MutationScope exclude to stop the installer." >&2
    exit 1
fi
grep -Fq 'exclude **/MutationScope.jvm.kt from jvmTest manually' "$tmp_root/gated-edited-kotlin-anchor.log"
cmp "$tmp_root/gated-edited-kotlin-anchor" "$gated_root/build.gradle.kts"
cp "$tmp_root/gated-root-installed" "$gated_root/build.gradle.kts"

unknown_targets="$tmp_root/unknown-targets"
mkdir -p "$unknown_targets"
cat > "$unknown_targets/build.gradle.kts" <<'EOF'
plugins {
    kotlin("multiplatform") version "2.5.0"
}
kotlin { jvm(); addTargetsFromConvention() }
EOF
"$bootstrap_command" install "$unknown_targets" --kmp --print-snippet >"$tmp_root/unknown-preview.log" 2>&1
grep -Fq 'KMP mode: gated' "$tmp_root/unknown-preview.log"

cat > "$unknown_targets/build.gradle.kts" <<'EOF'
plugins {
    kotlin("multiplatform") version "2.5.0"
}
kotlin { jvm(); println("${addTargetsFromConvention()}") }
EOF
"$bootstrap_command" install "$unknown_targets" --kmp --print-snippet >"$tmp_root/interpolation-preview.log" 2>&1
grep -Fq 'KMP mode: gated' "$tmp_root/interpolation-preview.log"

root_conflict="$tmp_root/root-conflict"
mkdir -p "$root_conflict/core"
printf '%s\n' 'include(":core")' > "$root_conflict/settings.gradle.kts"
cat > "$root_conflict/build.gradle.kts" <<'EOF'
plugins {
    id("org.jetbrains.kotlin.multiplatform") version "2.3.0" apply false
}
EOF
cat > "$root_conflict/core/build.gradle.kts" <<'EOF'
plugins {
    kotlin("multiplatform") version "2.5.0"
}
kotlin { jvm(); iosArm64() }
EOF
cp "$root_conflict/build.gradle.kts" "$tmp_root/root-conflict-before"
if "$bootstrap_command" install "$root_conflict" --kmp --module :core >"$tmp_root/root-conflict.log" 2>&1; then
    echo "Expected a conflicting root Kotlin plugin pin to be rejected." >&2
    exit 1
fi
grep -Fq "root Kotlin pin '2.3.0' conflicts" "$tmp_root/root-conflict.log"
cmp "$tmp_root/root-conflict-before" "$root_conflict/build.gradle.kts"
[[ ! -e "$root_conflict/.mutation-testing" ]]

preview_project="$tmp_root/preview-project"
write_minimal_project "$preview_project"
preview_then_install "$preview_project" minimal-jvm
grep -Eq '^Or run directly: cd .+ && gradle mutationResults$' "$tmp_root/minimal-jvm-install.log"
grep -Fxq '+++ b/settings.gradle.kts' "$tmp_root/minimal-jvm-preview.diff"
grep -Fxq '+    id("io.github.anschnapp.mutflow") version "1.10.0"' "$tmp_root/minimal-jvm-preview.diff"

preview_gated="$tmp_root/preview-gated"
mkdir -p "$preview_gated"
cat > "$preview_gated/build.gradle.kts" <<'EOF'
plugins {
    kotlin("multiplatform") version "2.5.0"
}
kotlin { jvm(); iosArm64() }
EOF
preview_then_install "$preview_gated" gated-same-file --kmp --gated
grep -Fxq '+    id("io.github.anschnapp.mutflow") version "1.10.0" apply false' \
  "$tmp_root/gated-same-file-preview.diff"

jvm_convention="$tmp_root/jvm-convention"
mkdir -p "$jvm_convention/app" "$jvm_convention/build-logic/gradle"
printf '%s\n' 'includeBuild("build-logic")' 'include(":app")' > "$jvm_convention/settings.gradle.kts"
printf '%s\n' '[versions]' 'kotlin = "2.5.0"' > "$jvm_convention/build-logic/gradle/libs.versions.toml"
cat > "$jvm_convention/app/build.gradle.kts" <<'EOF'
plugins {
    id("fixture.jvm-library")
}
EOF
for kotlin_override in no yes; do
  if [[ "$kotlin_override" == "yes" ]]; then
    expect_refusal "$jvm_convention" jvm-convention --module :app --kotlin-version 2.5.0
  else
    expect_refusal "$jvm_convention" jvm-convention --module :app
  fi
  grep -Fq 'applies Kotlin/JVM through a convention plugin' "$tmp_root/jvm-convention.log"
  grep -Fq 'in the convention plugin, or follow docs/how-to/manual-setup.md' "$tmp_root/jvm-convention.log"
done
[[ ! -e "$jvm_convention/.mutation-testing" && ! -e "$jvm_convention/build.gradle.kts" ]]

write_id_jvm_module() {
  mkdir -p "$1"
  cat > "$1/build.gradle.kts" <<'EOF'
plugins {
    id("org.jetbrains.kotlin.jvm")
}

dependencies {
    testImplementation(kotlin("test"))
}
EOF
}

id_override="$tmp_root/id-override"
write_id_jvm_module "$id_override"
preview_then_install "$id_override" id-override --kotlin-version 2.5.0
grep -Fq 'Resolved Kotlin plugin pin: 2.5.0 (source: --kotlin-version)' "$tmp_root/id-override-install.log"
grep -Fq 'Mode: JVM' "$tmp_root/id-override-install.log"
grep -Fq 'id("io.github.anschnapp.mutflow") version "1.10.0"' "$id_override/build.gradle.kts"
expect_refusal "$id_override" id-override-kmp --kmp --kotlin-version 2.5.0
grep -Fq -- '--kmp requires a Kotlin Multiplatform plugin' "$tmp_root/id-override-kmp.log"

stale_mutflow="$tmp_root/stale-mutflow"
write_minimal_project "$stale_mutflow"
perl -0pi -e 's/(kotlin\("jvm"\) version "2\.5\.0")/$1\n    id("io.github.anschnapp.mutflow") version "1.9.0"/' "$stale_mutflow/build.gradle.kts"
expect_refusal "$stale_mutflow" stale-mutflow
grep -Fq 'existing mutflow plugin is not pinned to the supported version 1.10.0' "$tmp_root/stale-mutflow.log"

# A MutFlow class reference, such as the aggregate MutationScope typealias generator, is not a plugin declaration.
mutflow_reference="$tmp_root/mutflow-reference"
write_minimal_project "$mutflow_reference"
printf '\nval mutationScopeTarget = "io.github.anschnapp.mutflow.MutFlow"\n' >> "$mutflow_reference/build.gradle.kts"
preview_then_install "$mutflow_reference" mutflow-reference
grep -Fq 'id("io.github.anschnapp.mutflow") version "1.10.0"' "$mutflow_reference/build.gradle.kts"

commented_include="$tmp_root/commented-include"
write_id_jvm_module "$commented_include"
mkdir -p "$commented_include/legacy/gradle" "$commented_include/conventions/gradle"
cat > "$commented_include/settings.gradle.kts" <<'EOF'
// includeBuild("legacy")
/*
includeBuild("legacy")
*/
includeBuild("conventions") // includeBuild("legacy")
rootProject.name = "commented-include"
EOF
printf '%s\n' '[versions]' 'kotlin = "2.3.0"' > "$commented_include/legacy/gradle/libs.versions.toml"
printf '%s\n' '[versions]' 'kotlin = "2.5.0"' > "$commented_include/conventions/gradle/libs.versions.toml"
preview_then_install "$commented_include" commented-include
grep -Fq 'Resolved Kotlin plugin pin: 2.5.0 (source: included-build catalog conventions/gradle/libs.versions.toml)' \
  "$tmp_root/commented-include-install.log"

files_catalog="$tmp_root/files-catalog"
write_id_jvm_module "$files_catalog"
mkdir -p "$files_catalog/build-logic" "$files_catalog/catalogs"
cat > "$files_catalog/settings.gradle.kts" <<'EOF'
pluginManagement {
    includeBuild("build-logic")
}
rootProject.name = "files-catalog"
EOF
cat > "$files_catalog/build-logic/settings.gradle.kts" <<'EOF'
dependencyResolutionManagement {
    versionCatalogs {
        // create("old") { from(files("../catalogs/old.toml")) }
        create("libs") {
            from(files("../catalogs/kotlin.toml"))
        }
    }
}
EOF
printf '%s\n' '[versions]' 'kotlin = "2.3.0"' > "$files_catalog/catalogs/old.toml"
printf '%s\n' '[versions]' 'kotlin = "2.5.0"' > "$files_catalog/catalogs/kotlin.toml"
preview_then_install "$files_catalog" files-catalog
grep -Fq 'Resolved Kotlin plugin pin: 2.5.0 (source: included-build catalog build-logic/../catalogs/kotlin.toml)' \
  "$tmp_root/files-catalog-install.log"

stub_bin="$tmp_root/stub-bin"
mkdir -p "$stub_bin"
cat > "$stub_bin/gradle" <<'EOF'
#!/usr/bin/env bash
if [[ -n "${STUB_GRADLE_VERSION:-}" ]]; then
  echo "org.jetbrains.kotlin:kotlin-compiler-embeddable:${STUB_GRADLE_VERSION}"
  exit 0
fi
echo "stub-gradle: offline, could not resolve kotlinCompilerClasspath" >&2
exit 3
EOF
chmod +x "$stub_bin/gradle"
gradle_fallback="$tmp_root/gradle-fallback"
write_id_jvm_module "$gradle_fallback"
PATH="$stub_bin:$PATH" expect_refusal "$gradle_fallback" gradle-fallback-failure
grep -Fq 'Gradle fallback failed (exit 3)' "$tmp_root/gradle-fallback-failure.log"
grep -Fq 'gradle: stub-gradle: offline, could not resolve kotlinCompilerClasspath' \
  "$tmp_root/gradle-fallback-failure.log"
grep -Fq 'Looked in: --kotlin-version' "$tmp_root/gradle-fallback-failure.log"
PATH="$stub_bin:$PATH" STUB_GRADLE_VERSION=2.5.0 preview_then_install "$gradle_fallback" gradle-fallback
grep -Fq 'Resolved Kotlin plugin pin: 2.5.0 (source: Gradle dependencyInsight kotlinCompilerClasspath)' \
  "$tmp_root/gradle-fallback-install.log"

groovy_settings="$tmp_root/groovy-settings"
write_minimal_project "$groovy_settings"
printf '%s\n' "rootProject.name = 'groovy-settings'" > "$groovy_settings/settings.gradle"
preview_then_install "$groovy_settings" groovy-settings
if grep -Fq 'settings.gradle.kts' "$tmp_root/groovy-settings-preview.diff"; then
  echo "Preview created settings.gradle.kts next to a Groovy settings.gradle." >&2
  exit 1
fi
[[ ! -e "$groovy_settings/settings.gradle.kts" ]]
grep -Fq 'Existing Groovy settings.gradle — only adding the results included build' \
  "$tmp_root/groovy-settings-install.log"
printf '%s\n' "rootProject.name = 'groovy-settings'" '' 'includeBuild(".mutation-testing/mutation-results-src")' \
  > "$tmp_root/groovy-settings-expected"
cmp "$tmp_root/groovy-settings-expected" "$groovy_settings/settings.gradle"
snapshot_tree "$groovy_settings" > "$tmp_root/groovy-settings-first.tree"
"$bootstrap_command" install "$groovy_settings" >"$tmp_root/groovy-settings-reinstall.log" 2>&1
snapshot_tree "$groovy_settings" > "$tmp_root/groovy-settings-second.tree"
cmp "$tmp_root/groovy-settings-first.tree" "$tmp_root/groovy-settings-second.tree"

echo "OMP and Copilot adapter bootstrap checks passed."
