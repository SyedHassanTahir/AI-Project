"""Curated 10-problem demo dataset for Phase 6 seeding (DEVOPS-04, TEST-11).

Each problem includes:
- Complete metadata (statement, formats, constraints, difficulty, tags, comparison mode)
- Starter code for all 4 supported languages (python, cpp, java, javascript)
- A verified Python reference solution
- 2 public examples and 8 hidden test cases (including edge cases and larger inputs)
"""

from app.models.problem import ComparisonMode, ProblemDifficulty


def _starters(py_hint: str = "# Write your solution here\n") -> dict[str, str]:
    return {
        "python": py_hint,
        "cpp": (
            "#include <iostream>\n"
            "using namespace std;\n\n"
            "int main() {\n"
            "    ios::sync_with_stdio(false);\n"
            "    cin.tie(nullptr);\n"
            "    // Write your solution here\n"
            "    return 0;\n"
            "}\n"
        ),
        "java": (
            "import java.util.*;\n\n"
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        Scanner sc = new Scanner(System.in);\n"
            "        // Write your solution here\n"
            "    }\n"
            "}\n"
        ),
        "javascript": (
            "const fs = require('fs');\n"
            "const input = fs.readFileSync(0, 'utf8').trim();\n"
            "// Write your solution here\n"
        ),
    }


DEMO_PROBLEMS: list[dict[str, object]] = [
    {
        "title": "Sum of Two Integers",
        "slug": "sum-of-two-integers",
        "statement_md": "Given two integers `a` and `b`, output their sum `a + b`.",
        "input_format": "A single line containing two space-separated integers `a` and `b`.",
        "output_format": "A single integer representing `a + b`.",
        "constraints": "-10^9 <= a, b <= 10^9",
        "difficulty": ProblemDifficulty.EASY,
        "tags": ["math", "basics"],
        "comparison_mode": ComparisonMode.IGNORE_TRAILING_WHITESPACE,
        "ai_weight_pct": 20,
        "marking_notes": "Must read arbitrary integers in O(1) time and space.",
        "reference_solution_code": (
            "a, b = map(int, input().split())\n"
            "print(a + b)\n"
        ),
        "starter_codes": _starters("a, b = map(int, input().split())\n# Print a + b\n"),
        "public_tests": [
            ("2 3\n", "5\n"),
            ("-4 10\n", "6\n"),
        ],
        "hidden_tests": [
            ("0 0\n", "0\n"),
            ("-5 -7\n", "-12\n"),
            ("1000000000 1000000000\n", "2000000000\n"),
            ("-1000000000 -1000000000\n", "-2000000000\n"),
            ("123456789 -123456789\n", "0\n"),
            ("42 0\n", "42\n"),
            ("999999999 1\n", "1000000000\n"),
            ("-1 1\n", "0\n"),
        ],
    },
    {
        "title": "Even or Odd",
        "slug": "even-or-odd",
        "statement_md": (
            "Given an integer `n`, print `EVEN` if it is divisible by 2, otherwise `ODD`."
        ),
        "input_format": "A single integer `n`.",
        "output_format": "Print `EVEN` or `ODD` in uppercase.",
        "constraints": "-10^12 <= n <= 10^12",
        "difficulty": ProblemDifficulty.EASY,
        "tags": ["conditionals", "math"],
        "comparison_mode": ComparisonMode.EXACT,
        "ai_weight_pct": 20,
        "marking_notes": "Use modulo; handle negative integers and zero correctly.",
        "reference_solution_code": (
            "n = int(input().strip())\n"
            "print('EVEN' if n % 2 == 0 else 'ODD')\n"
        ),
        "starter_codes": _starters("n = int(input().strip())\n# Print EVEN or ODD\n"),
        "public_tests": [
            ("4\n", "EVEN\n"),
            ("7\n", "ODD\n"),
        ],
        "hidden_tests": [
            ("0\n", "EVEN\n"),
            ("-2\n", "EVEN\n"),
            ("-3\n", "ODD\n"),
            ("1\n", "ODD\n"),
            ("-1\n", "ODD\n"),
            ("1000000000000\n", "EVEN\n"),
            ("999999999999\n", "ODD\n"),
            ("-999999999998\n", "EVEN\n"),
        ],
    },
    {
        "title": "Reverse Words",
        "slug": "reverse-words",
        "statement_md": (
            "Given a line of space-separated words, output the words in reverse order "
            "separated by single spaces."
        ),
        "input_format": "A single line containing one or more words separated by spaces.",
        "output_format": "The words in reverse order on one line.",
        "constraints": "1 <= number of words <= 1000",
        "difficulty": ProblemDifficulty.EASY,
        "tags": ["strings"],
        "comparison_mode": ComparisonMode.TOKEN,
        "ai_weight_pct": 20,
        "marking_notes": "Split on whitespace and reverse word order, not characters.",
        "reference_solution_code": (
            "words = input().split()\n"
            "print(' '.join(reversed(words)))\n"
        ),
        "starter_codes": _starters("words = input().split()\n# Reverse and print\n"),
        "public_tests": [
            ("hello world\n", "world hello\n"),
            ("one two three\n", "three two one\n"),
        ],
        "hidden_tests": [
            ("single\n", "single\n"),
            ("a b c d e\n", "e d c b a\n"),
            ("  multiple   spaces  here \n", "here spaces multiple\n"),
            ("1 2 3 4\n", "4 3 2 1\n"),
            ("OpenAI judge code\n", "code judge OpenAI\n"),
            ("x x y\n", "y x x\n"),
            ("first last\n", "last first\n"),
            ("alpha beta gamma delta\n", "delta gamma beta alpha\n"),
        ],
    },
    {
        "title": "Factorial",
        "slug": "factorial",
        "statement_md": "Compute `n!` (the factorial of non-negative integer `n`).",
        "input_format": "A single integer `n`.",
        "output_format": "A single integer equal to `n!`.",
        "constraints": "0 <= n <= 20",
        "difficulty": ProblemDifficulty.EASY,
        "tags": ["math", "loops"],
        "comparison_mode": ComparisonMode.IGNORE_TRAILING_WHITESPACE,
        "ai_weight_pct": 20,
        "marking_notes": "0! must equal 1. Iterative or recursive O(n) solution expected.",
        "reference_solution_code": (
            "n = int(input().strip())\n"
            "ans = 1\n"
            "for i in range(2, n + 1):\n"
            "    ans *= i\n"
            "print(ans)\n"
        ),
        "starter_codes": _starters("n = int(input().strip())\n# Compute n!\n"),
        "public_tests": [
            ("0\n", "1\n"),
            ("5\n", "120\n"),
        ],
        "hidden_tests": [
            ("1\n", "1\n"),
            ("2\n", "2\n"),
            ("3\n", "6\n"),
            ("4\n", "24\n"),
            ("6\n", "720\n"),
            ("10\n", "3628800\n"),
            ("12\n", "479001600\n"),
            ("20\n", "2432902008176640000\n"),
        ],
    },
    {
        "title": "Palindrome Check",
        "slug": "palindrome-check",
        "statement_md": (
            "Determine whether the given string is a palindrome when ignoring case "
            "and non-alphanumeric characters. Print `YES` or `NO`."
        ),
        "input_format": "A single line string `s`.",
        "output_format": "Print `YES` if palindrome, otherwise `NO`.",
        "constraints": "0 <= len(s) <= 10^5",
        "difficulty": ProblemDifficulty.MEDIUM,
        "tags": ["strings", "two-pointers"],
        "comparison_mode": ComparisonMode.EXACT,
        "ai_weight_pct": 20,
        "marking_notes": "Normalize to lowercase alphanumerics; O(n) time preferred.",
        "reference_solution_code": (
            "import sys\n"
            "s = sys.stdin.read()\n"
            "cleaned = ''.join(ch.lower() for ch in s if ch.isalnum())\n"
            "print('YES' if cleaned == cleaned[::-1] else 'NO')\n"
        ),
        "starter_codes": _starters("import sys\ns = sys.stdin.read()\n# Print YES or NO\n"),
        "public_tests": [
            ("A man, a plan, a canal: Panama\n", "YES\n"),
            ("race a car\n", "NO\n"),
        ],
        "hidden_tests": [
            ("\n", "YES\n"),
            ("a\n", "YES\n"),
            ("ab\n", "NO\n"),
            ("0P\n", "NO\n"),
            ("12321\n", "YES\n"),
            ("Was it a car or a cat I saw?\n", "YES\n"),
            ("No lemon, no melon\n", "YES\n"),
            ("Hello, World!\n", "NO\n"),
        ],
    },
    {
        "title": "Array Average",
        "slug": "array-average",
        "statement_md": "Given `n` floating-point numbers, print their arithmetic mean.",
        "input_format": "First line: integer `n`. Second line: `n` space-separated numbers.",
        "output_format": "A single floating-point number (accepted within tolerance `1e-6`).",
        "constraints": "1 <= n <= 10^4",
        "difficulty": ProblemDifficulty.EASY,
        "tags": ["math", "arrays"],
        "comparison_mode": ComparisonMode.FLOAT_TOLERANCE,
        "float_epsilon": 1e-6,
        "ai_weight_pct": 20,
        "marking_notes": "Demonstrates floating-point tolerance comparison.",
        "reference_solution_code": (
            "n = int(input().strip())\n"
            "nums = list(map(float, input().split()))\n"
            "print(f'{sum(nums) / n:.6f}')\n"
        ),
        "starter_codes": _starters(
            "n = int(input().strip())\nnums = list(map(float, input().split()))\n"
        ),
        "public_tests": [
            ("3\n1 2 3\n", "2.000000\n"),
            ("2\n1 2\n", "1.500000\n"),
        ],
        "hidden_tests": [
            ("1\n5\n", "5.000000\n"),
            ("4\n-2 -4 -6 -8\n", "-5.000000\n"),
            ("3\n0 0 0\n", "0.000000\n"),
            ("3\n1 1 2\n", "1.333333\n"),
            ("5\n1.5 2.5 3.5 4.5 5.5\n", "3.500000\n"),
            ("4\n10 20 30 40\n", "25.000000\n"),
            ("2\n-1.5 1.5\n", "0.000000\n"),
            ("6\n1 2 3 4 5 6\n", "3.500000\n"),
        ],
    },
    {
        "title": "Fibonacci Number",
        "slug": "fibonacci-number",
        "statement_md": (
            "Compute the `n`-th Fibonacci number where `F(0) = 0`, `F(1) = 1`, "
            "and `F(n) = F(n-1) + F(n-2)`."
        ),
        "input_format": "A single integer `n`.",
        "output_format": "A single integer `F(n)`.",
        "constraints": "0 <= n <= 50",
        "difficulty": ProblemDifficulty.MEDIUM,
        "tags": ["dp", "math"],
        "comparison_mode": ComparisonMode.IGNORE_TRAILING_WHITESPACE,
        "ai_weight_pct": 25,
        "marking_notes": "Flag naive O(2^n) recursion; iterative DP O(n) required.",
        "reference_solution_code": (
            "n = int(input().strip())\n"
            "a, b = 0, 1\n"
            "for _ in range(n):\n"
            "    a, b = b, a + b\n"
            "print(a)\n"
        ),
        "starter_codes": _starters("n = int(input().strip())\n# Print F(n)\n"),
        "public_tests": [
            ("0\n", "0\n"),
            ("7\n", "13\n"),
        ],
        "hidden_tests": [
            ("1\n", "1\n"),
            ("2\n", "1\n"),
            ("3\n", "2\n"),
            ("5\n", "5\n"),
            ("10\n", "55\n"),
            ("20\n", "6765\n"),
            ("30\n", "832040\n"),
            ("40\n", "102334155\n"),
        ],
    },
    {
        "title": "Count Vowels",
        "slug": "count-vowels",
        "statement_md": (
            "Count how many English vowels (`a, e, i, o, u`, case-insensitive) "
            "appear in the input string."
        ),
        "input_format": "A single line string `s`.",
        "output_format": "A single integer equal to the vowel count.",
        "constraints": "0 <= len(s) <= 10^5",
        "difficulty": ProblemDifficulty.EASY,
        "tags": ["strings", "basics"],
        "comparison_mode": ComparisonMode.IGNORE_TRAILING_WHITESPACE,
        "ai_weight_pct": 20,
        "marking_notes": "Handle both uppercase and lowercase vowels.",
        "reference_solution_code": (
            "import sys\n"
            "s = sys.stdin.read()\n"
            "print(sum(1 for ch in s.lower() if ch in 'aeiou'))\n"
        ),
        "starter_codes": _starters("import sys\ns = sys.stdin.read()\n# Count vowels\n"),
        "public_tests": [
            ("hello\n", "2\n"),
            ("AEIOU\n", "5\n"),
        ],
        "hidden_tests": [
            ("\n", "0\n"),
            ("rhythm\n", "0\n"),
            ("Online Code Judge\n", "7\n"),
            ("aEiOu\n", "5\n"),
            ("12345!@#\n", "0\n"),
            ("programming\n", "3\n"),
            ("bbbbbbbb\n", "0\n"),
            ("education\n", "5\n"),
        ],
    },
    {
        "title": "Maximum Subarray Sum",
        "slug": "maximum-subarray-sum",
        "statement_md": (
            "Given an array of `n` integers (possibly negative), find the maximum sum "
            "of any contiguous non-empty subarray."
        ),
        "input_format": "First line: integer `n`. Second line: `n` space-separated integers.",
        "output_format": "A single integer: the maximum contiguous subarray sum.",
        "constraints": "1 <= n <= 10^5, -10^9 <= a[i] <= 10^9",
        "difficulty": ProblemDifficulty.MEDIUM,
        "tags": ["arrays", "dp", "kadane"],
        "comparison_mode": ComparisonMode.IGNORE_TRAILING_WHITESPACE,
        "ai_weight_pct": 25,
        "marking_notes": "Expect Kadane's algorithm O(n) time, O(1) space. Flag O(n^2) loops.",
        "reference_solution_code": (
            "n = int(input().strip())\n"
            "arr = list(map(int, input().split()))\n"
            "best = cur = arr[0]\n"
            "for x in arr[1:]:\n"
            "    cur = max(x, cur + x)\n"
            "    best = max(best, cur)\n"
            "print(best)\n"
        ),
        "starter_codes": _starters(
            "n = int(input().strip())\narr = list(map(int, input().split()))\n"
        ),
        "public_tests": [
            ("9\n-2 1 -3 4 -1 2 1 -5 4\n", "6\n"),
            ("1\n5\n", "5\n"),
        ],
        "hidden_tests": [
            ("1\n-7\n", "-7\n"),
            ("4\n-1 -2 -3 -4\n", "-1\n"),
            ("5\n1 2 3 4 5\n", "15\n"),
            ("3\n0 0 0\n", "0\n"),
            ("6\n5 -9 6 -2 3 -1\n", "7\n"),
            ("4\n10 -1 10 -1\n", "19\n"),
            ("5\n-5 4 -1 2 -5\n", "5\n"),
            ("2\n-100 50\n", "50\n"),
        ],
    },
    {
        "title": "Balanced Parentheses",
        "slug": "balanced-parentheses",
        "statement_md": (
            "Given a string containing only `(`, `)`, `{`, `}`, `[`, and `]`, "
            "print `VALID` if the brackets are properly nested and balanced, otherwise `INVALID`."
        ),
        "input_format": "A single line containing bracket characters (possibly empty).",
        "output_format": "Print `VALID` or `INVALID`.",
        "constraints": "0 <= len(s) <= 10^5",
        "difficulty": ProblemDifficulty.HARD,
        "tags": ["stack", "strings"],
        "comparison_mode": ComparisonMode.EXACT,
        "ai_weight_pct": 25,
        "marking_notes": "Must use a stack in O(n). Counting alone fails on interleaved brackets.",
        "reference_solution_code": (
            "import sys\n"
            "s = sys.stdin.read().strip()\n"
            "pairs = {')': '(', ']': '[', '}': '{'}\n"
            "stack = []\n"
            "ok = True\n"
            "for ch in s:\n"
            "    if ch in '([{':\n"
            "        stack.append(ch)\n"
            "    elif ch in pairs:\n"
            "        if not stack or stack.pop() != pairs[ch]:\n"
            "            ok = False\n"
            "            break\n"
            "print('VALID' if ok and not stack else 'INVALID')\n"
        ),
        "starter_codes": _starters(
            "import sys\ns = sys.stdin.read().strip()\n# Print VALID or INVALID\n"
        ),
        "public_tests": [
            ("()[]{}\n", "VALID\n"),
            ("([)]\n", "INVALID\n"),
        ],
        "hidden_tests": [
            ("\n", "VALID\n"),
            ("(\n", "INVALID\n"),
            (")\n", "INVALID\n"),
            ("{[()]}\n", "VALID\n"),
            ("{[(()])}\n", "INVALID\n"),
            ("((((()))))\n", "VALID\n"),
            ("((())\n", "INVALID\n"),
            ("[{}]({[]})\n", "VALID\n"),
        ],
    },
]
