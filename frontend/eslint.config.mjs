// 画面の ESLint の設定（I551）。
// Create React App の規則（eslint-config-react-app 7.0.1 の index.js・jest.js）を、ESLint 10 に対応をうたうプラグインで移した。
// - 名前の変わった規則は新しい名前（import/* → import-x/*・testing-library の改名・no-new-object → no-object-constructor など）
// - プラグインから消えた規則・非推奨の書式の規則・ESLint 10 に対応するプラグインが無い react/*・jsx-a11y/*・jest/* は入れていない
//   （react・jsx-a11y は #517、Vitest 用の規則は TypeScript を上げた後に #560 で入れる）
// 規則を足す・強めるのは #517〜#519。
import globals from 'globals';
import tseslint from 'typescript-eslint';
import reactHooks from 'eslint-plugin-react-hooks';
import importX from 'eslint-plugin-import-x';
import security from 'eslint-plugin-security';
import testingLibrary from 'eslint-plugin-testing-library';

// CRA の基本の規則と TypeScript の上書き（react-hooks/exhaustive-deps は error に強めている）
const CODE_RULES = {
  "array-callback-return": "warn",
  "eqeqeq": [
    "warn",
    "smart"
  ],
  "no-caller": "warn",
  "no-cond-assign": [
    "warn",
    "except-parens"
  ],
  "no-const-assign": "warn",
  "no-control-regex": "warn",
  "no-delete-var": "warn",
  "no-dupe-args": "warn",
  "no-dupe-keys": "warn",
  "no-duplicate-case": "warn",
  "no-empty-character-class": "warn",
  "no-empty-pattern": "warn",
  "no-eval": "warn",
  "no-ex-assign": "warn",
  "no-extend-native": "warn",
  "no-extra-bind": "warn",
  "no-extra-label": "warn",
  "no-fallthrough": "warn",
  "no-func-assign": "warn",
  "no-implied-eval": "warn",
  "no-invalid-regexp": "warn",
  "no-iterator": "warn",
  "no-label-var": "warn",
  "no-labels": [
    "warn",
    {
      "allowLoop": true,
      "allowSwitch": false
    }
  ],
  "no-lone-blocks": "warn",
  "no-loop-func": "warn",
  "no-multi-str": "warn",
  "no-global-assign": "warn",
  "no-unsafe-negation": "warn",
  "no-new-func": "warn",
  "no-object-constructor": "warn",
  "no-new-native-nonconstructor": "warn",
  "no-new-wrappers": "warn",
  "no-obj-calls": "warn",
  "no-octal": "warn",
  "no-octal-escape": "warn",
  "no-regex-spaces": "warn",
  "no-restricted-syntax": [
    "warn",
    "WithStatement"
  ],
  "no-script-url": "warn",
  "no-self-assign": "warn",
  "no-self-compare": "warn",
  "no-sequences": "warn",
  "no-shadow-restricted-names": "warn",
  "no-sparse-arrays": "warn",
  "no-template-curly-in-string": "warn",
  "no-this-before-super": "warn",
  "no-throw-literal": "warn",
  "no-restricted-globals": [
    "error",
    "addEventListener",
    "blur",
    "close",
    "closed",
    "confirm",
    "defaultStatus",
    "defaultstatus",
    "event",
    "external",
    "find",
    "focus",
    "frameElement",
    "frames",
    "history",
    "innerHeight",
    "innerWidth",
    "length",
    "location",
    "locationbar",
    "menubar",
    "moveBy",
    "moveTo",
    "name",
    "onblur",
    "onerror",
    "onfocus",
    "onload",
    "onresize",
    "onunload",
    "open",
    "opener",
    "opera",
    "outerHeight",
    "outerWidth",
    "pageXOffset",
    "pageYOffset",
    "parent",
    "print",
    "removeEventListener",
    "resizeBy",
    "resizeTo",
    "screen",
    "screenLeft",
    "screenTop",
    "screenX",
    "screenY",
    "scroll",
    "scrollbars",
    "scrollBy",
    "scrollTo",
    "scrollX",
    "scrollY",
    "self",
    "status",
    "statusbar",
    "stop",
    "toolbar",
    "top"
  ],
  "no-unreachable": "warn",
  "no-unused-labels": "warn",
  "no-useless-computed-key": "warn",
  "no-useless-concat": "warn",
  "no-useless-escape": "warn",
  "no-useless-rename": [
    "warn",
    {
      "ignoreDestructuring": false,
      "ignoreImport": false,
      "ignoreExport": false
    }
  ],
  "no-with": "warn",
  "react-hooks/exhaustive-deps": "error",
  "require-yield": "warn",
  "strict": [
    "warn",
    "never"
  ],
  "unicode-bom": [
    "warn",
    "never"
  ],
  "use-isnan": "warn",
  "valid-typeof": "warn",
  "no-restricted-properties": [
    "error",
    {
      "object": "require",
      "property": "ensure",
      "message": "Please use import() instead. More info: https://facebook.github.io/create-react-app/docs/code-splitting"
    },
    {
      "object": "System",
      "property": "import",
      "message": "Please use import() instead. More info: https://facebook.github.io/create-react-app/docs/code-splitting"
    }
  ],
  "getter-return": "warn",
  "import-x/first": "error",
  "import-x/no-amd": "error",
  "import-x/no-anonymous-default-export": "warn",
  "import-x/no-webpack-loader-syntax": "error",
  "react-hooks/rules-of-hooks": "error",
  "@typescript-eslint/consistent-type-assertions": "warn",
  "@typescript-eslint/no-array-constructor": "warn",
  "@typescript-eslint/no-redeclare": "warn",
  "@typescript-eslint/no-use-before-define": [
    "warn",
    {
      "functions": false,
      "classes": false,
      "variables": false,
      "typedefs": false
    }
  ],
  "@typescript-eslint/no-unused-expressions": [
    "error",
    {
      "allowShortCircuit": true,
      "allowTernary": true,
      "allowTaggedTemplates": true
    }
  ],
  "@typescript-eslint/no-unused-vars": [
    "warn",
    {
      "args": "none",
      "ignoreRestSiblings": true
    }
  ],
  "@typescript-eslint/no-useless-constructor": "warn",
  // アイコンを 1 つずつのファイルから既定の読み込みで読むと、Vite 8 の開発のサーバー・本番のビルドでは部品でなく
  // 入れ物（{ __esModule, default }）になり、描くときに画面ごと落ちる（package.json の "type": "module"・I776）。
  // @mui/material/* は ESM のファイルに解決されるので止めない
  "no-restricted-imports": [
    "error",
    {
      "patterns": [
        {
          "group": ["@mui/icons-material/*"],
          "message": "アイコンは import { Close as CloseIcon } from '@mui/icons-material' の形で読んでください（1 つずつのファイルの既定の読み込みは画面が落ちる・I776）"
        }
      ]
    }
  ]
};

// CRA のテストの上書き（testing-library。jest/* は入れていない）
const TEST_RULES = {
  "testing-library/await-async-queries": "error",
  "testing-library/await-async-utils": "error",
  "testing-library/no-await-sync-queries": "error",
  "testing-library/no-container": "error",
  "testing-library/no-debugging-utils": "error",
  "testing-library/no-dom-import": [
    "error",
    "react"
  ],
  "testing-library/no-node-access": "error",
  "testing-library/no-promise-in-fire-event": "error",
  "testing-library/no-unnecessary-act": "error",
  "testing-library/no-wait-for-multiple-assertions": "error",
  "testing-library/no-wait-for-side-effects": "error",
  "testing-library/no-wait-for-snapshot": "error",
  "testing-library/prefer-find-by": "error",
  "testing-library/prefer-presence-queries": "error",
  "testing-library/prefer-query-by-disappearance": "error",
  "testing-library/prefer-screen-queries": "error",
  "testing-library/render-result-naming-convention": "error"
};

export default [
  { ignores: ['build/**'] },
  {
    files: ['src/**/*.{ts,tsx}'],
    languageOptions: {
      parser: tseslint.parser,
      ecmaVersion: 2022,
      sourceType: 'module',
      parserOptions: { ecmaFeatures: { jsx: true } },
      // 画面は Vite で動くので Node の値（process.env など）は使えない。環境変数は import.meta.env（I551）
      globals: { ...globals.browser },
    },
    plugins: {
      '@typescript-eslint': tseslint.plugin,
      'react-hooks': reactHooks,
      'import-x': importX,
    },
    rules: {
      ...CODE_RULES,
      'no-restricted-globals': [
        ...CODE_RULES['no-restricted-globals'],
        { name: 'process', message: '画面では process.env は使えません。import.meta.env を使ってください' },
      ],
    },
  },
  security.configs.recommended,
  {
    files: ['src/**/__tests__/**/*.{ts,tsx}', 'src/**/*.{spec,test}.{ts,tsx}'],
    languageOptions: { globals: { ...globals.vitest } },
    plugins: { 'testing-library': testingLibrary },
    rules: TEST_RULES,
  },
];
