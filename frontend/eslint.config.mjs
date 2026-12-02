import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = [
  ...nextVitals,
  ...nextTs,
  {
    ignores: [
      ".next/**",
      ".next-e2e/**",
      "playwright-report/**",
      "test-results/**",
      "out/**",
      "build/**",
      "next-env.d.ts",
    ],
  },
  {
    files: ["e2e/**/*.ts"],
    rules: {
      // Playwright fixture callbacks accept a parameter named `use`, which is not a React Hook
      "react-hooks/rules-of-hooks": "off",
    },
  },
];

export default eslintConfig;
