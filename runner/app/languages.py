"""Language runtime specifications and prebuilt sandbox image mapping."""

from dataclasses import dataclass


@dataclass(frozen=True)
class LanguageSpec:
    """Configuration for executing one programming language in a sandbox."""

    name: str
    image: str
    source_file: str
    compile_cmd: str | None
    run_cmd: str


LANGUAGE_SPECS: dict[str, LanguageSpec] = {
    "python": LanguageSpec(
        name="python",
        image="ocj-sandbox-python:latest",
        source_file="solution.py",
        compile_cmd=None,
        run_cmd="python3 -I /work/solution.py",
    ),
    "cpp": LanguageSpec(
        name="cpp",
        image="ocj-sandbox-cpp:latest",
        source_file="solution.cpp",
        compile_cmd="g++ -std=c++17 -O2 /work/solution.cpp -o /work/solution",
        run_cmd="/work/solution",
    ),
    "c": LanguageSpec(
        name="c",
        image="ocj-sandbox-cpp:latest",
        source_file="solution.c",
        compile_cmd="gcc -std=c17 -O2 /work/solution.c -o /work/solution",
        run_cmd="/work/solution",
    ),
    "java": LanguageSpec(
        name="java",
        image="ocj-sandbox-java:latest",
        source_file="Main.java",
        compile_cmd="javac -d /work /work/Main.java",
        run_cmd="java -cp /work -XX:+ExitOnOutOfMemoryError Main",
    ),
    "javascript": LanguageSpec(
        name="javascript",
        image="ocj-sandbox-node:latest",
        source_file="solution.js",
        compile_cmd=None,
        run_cmd="node /work/solution.js",
    ),
}
