# KMP convention-plugin fixture

This fixture intentionally applies Kotlin and Android from an included
`build-logic` convention plugin. The module build files contain no Kotlin or
Android plugin version pin.

Run the fixture with:

```bash
./gradlew build
```

Set `fixture.android=false` on hosts without the Android SDK or a compatible
JDK:

```bash
./gradlew -Pfixture.android=false build
```
