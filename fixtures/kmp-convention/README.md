# KMP convention-plugin fixture

This fixture intentionally applies Kotlin and Android from an included
`build-logic` convention plugin. The module build files contain no Kotlin or
Android plugin version pin. `build-logic/gradle/libs.versions.toml` pins the
Kotlin, Android Gradle plugin, and coroutines versions; the root settings share
that catalog with the convention plugin.

`core` declares `expect fun platformName()` with actuals in `jvmMain`,
`androidMain`, and the intermediate `iosMain` source set. A gated mutation run
therefore compiles iOS only while Kotlin's default hierarchy template stays
applied.

Run the fixture with:

```bash
./gradlew build
```

Set `fixture.android=false` on hosts without the Android SDK or a compatible
JDK:

```bash
./gradlew -Pfixture.android=false build
```
