import { fileURLToPath } from 'node:url'
import { mergeConfig, defineConfig, configDefaults } from 'vitest/config'
import viteConfig from './vite.config'

// vite.config 以函数形式导出（Vite 8 的 mergeConfig 不支持合并回调配置），
// 这里先以测试模式解析出具体配置对象后再合并。
const resolvedViteConfig = viteConfig({ mode: 'test', command: 'serve' })

export default mergeConfig(
  resolvedViteConfig,
  defineConfig({
    test: {
      environment: 'jsdom',
      exclude: [...configDefaults.exclude, 'e2e/**'],
      root: fileURLToPath(new URL('./', import.meta.url)),
    },
  }),
)
