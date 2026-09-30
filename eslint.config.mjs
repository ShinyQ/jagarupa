import i18next from "eslint-plugin-i18next";
import tseslint from "typescript-eslint";

export default tseslint.config(
  // Bare `ignores` object = global ignores.
  {
    ignores: [
      ".next/**",
      "node_modules/**",
      "services/api/**",
      "test-results/**",
      "playwright-report/**",
      "lib/api-client/generated/**",
      "next-env.d.ts",
    ],
  },
  ...tseslint.configs.recommended,
  {
    rules: {
      // Underscore-prefixed bindings are values destructured only to keep them
      // out of a `...rest` spread.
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
  // FR-034: no user-visible literals in app and feature components. Design
  // system primitives in components/ui take their text through props. The
  // inherited chart and data-table primitives are unused by the seller surface
  // and still carry template English; localize them before first use.
  {
    files: ["app/**/*.{ts,tsx}", "components/**/*.{ts,tsx}"],
    ignores: [
      "components/ui/**",
      "components/charts/**",
      "components/data/**",
    ],
    plugins: { i18next },
    rules: {
      "i18next/no-literal-string": ["error", { mode: "jsx-text-only" }],
    },
  },
  {
    files: ["public/sw.js"],
    languageOptions: {
      globals: { self: "readonly", caches: "readonly", fetch: "readonly" },
    },
  },
);
