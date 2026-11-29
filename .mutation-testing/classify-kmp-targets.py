#!/usr/bin/env python3
"""Recognize simple supported KMP target declarations; otherwise require gating."""

import re
import sys
from pathlib import Path


def main() -> None:
    source = Path(sys.argv[1]).read_text(encoding="utf-8")
    if "${" in source:
        print("gated")
        return
    source = re.sub(r'//[^\n]*|/\*.*?\*/|"""[\s\S]*?"""|"(?:\\.|[^"\\])*"', '""', source, flags=re.S)
    if re.search(r"\b(?:val|var|fun|class|object|if|when|for|while|targets|apply)\b", source):
        print("gated")
        return
    if len(re.findall(r"\balias\s*\(", source)) > 1:
        print("gated")
        return
    calls = set(re.findall(r"\b([A-Za-z_][A-Za-z_0-9]*)\s*\(", source))
    allowed = {
        "kotlin", "alias", "jvm", "linuxX64", "mingwX64", "jvmToolchain",
        "mavenCentral", "google", "gradlePluginPortal", "implementation",
        "api", "compileOnly", "runtimeOnly", "testImplementation", "testRuntimeOnly",
    }
    print("direct" if "jvm" in calls and calls <= allowed else "gated")


if __name__ == "__main__":
    main()
