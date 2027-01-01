import { defineBuildConfig } from 'unbuild';

export default defineBuildConfig({
  entries: ['./src/index', './src/tokens', './src/v2-tokens'],
  outDir: 'dist',
  declaration: 'compatible',
  rollup: {
    emitCJS: true,
    esbuild: {
      target: 'es2020',
      jsx: 'automatic',
    },
  },
});
