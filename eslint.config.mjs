import tseslint from "typescript-eslint";

export default tseslint.config(
  // Bare `ignores` object = global ignores. Adding any other key here would
  // scope it to this config object only, and the tree would get linted.
  {
    ignores: [
      ".next/**",
      "node_modules/**",
      "services/api/**",
      "test-results/**",
      "playwright-report/**",
    ],
  },
  ...tseslint.configs.recommended,
  {
    rules: {
      // Underscore-prefixed bindings are the convention here for values that
      // are destructured only to keep them out of a `...rest` spread.
      "@typescript-eslint/no-unused-vars": [
        "error",
        {
          argsIgnorePattern: "^_",
          varsIgnorePattern: "^_",
          caughtErrorsIgnorePattern: "^_",
        },
      ],
    },
  },
);
