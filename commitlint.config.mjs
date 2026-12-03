const scopes = [
  "palettes",
  "ports",
  "ci",
  "deps",
  "docs",
  "deps-dev", // dependabot updates
];

/** @type {import('@commitlint/types').UserConfig} */
export default {
  extends: ["@commitlint/config-conventional"],
  plugins: [
    {
      rules: {
        // exclude dependabot for simplicity
        "body-line-length": ({ body, raw }, _when, max) => {
          if (/^Signed-off-by: dependabot\[bot\]/m.test(raw)) return [true];
          const long = (body ?? "")
            .split("\n")
            .some((line) => line.length > max);
          return [
            !long,
            `body's lines must not be longer than ${max} characters`,
          ];
        },
      },
    },
  ],
  rules: {
    "type-enum": [
      2,
      "always",
      [
        "build", // build system, cmake, dependencies
        "chore", // maintenance with no src or test change
        "ci", // github actions
        "docs", // *.md files, code comment-only changes
        "feat", // new user-facing capability
        "fix", // bug fix
        "perf", // performance with no behavior change otherwise
        "refactor", // restructuring with no behavior change
        "revert", // revert a previous commit
        "style", // formatting only
        "test", // tests only
      ],
    ],
    "scope-enum": [2, "always", scopes],
    "scope-empty": [2, "never"],
    "subject-case": [2, "always", "lower-case"],
    "subject-full-stop": [2, "never", "."],
    "header-max-length": [2, "always", 72],
    "body-max-line-length": [0],
    "body-line-length": [2, "always", 100],
  },
};
