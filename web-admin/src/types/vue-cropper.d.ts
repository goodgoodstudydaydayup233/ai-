/**
 * vue-cropper 类型声明
 * @description 该包自带 typings（lib/typings/index.d.ts）引用了未声明类型的 .vue 文件，
 * 导致 vue-tsc 报 TS7016。通过 tsconfig 的 paths 将 'vue-cropper' 映射到本文件，
 * 彻底绕过包内错误类型，同时提供最小可用的实例方法 / 事件类型。
 * @see https://github.com/xyxiao001/vue-cropper
 *
 * @example
 * ```typescript
 * import { VueCropper } from 'vue-cropper'
 * import 'vue-cropper/dist/index.css'
 * ```
 */
import type { App, ComponentOptionsMixin, DefineComponent } from 'vue'

/** 实时预览回调数据（@real-time 事件） */
type RealTimeData = {
  url: string
  img: Record<string, string>
  div: Record<string, string>
}

/** 组件实例方法（通过 ref 调用） */
type VueCropperMethods = {
  /** 缩放画布（正数放大，负数缩小） */
  changeScale(num: number): void
  /** 向左旋转 */
  rotateLeft(): void
  /** 向右旋转 */
  rotateRight(): void
  /** 重置裁剪区域 */
  resetImg(): void
  /** 获取裁剪后的 base64 数据 */
  getCropData(callback: (data: { url: string }) => void): void
  /** 获取裁剪后的 Blob 文件 */
  getCropBlob(callback: (blob: Blob) => void): void
}

/** 组件事件（模板中使用 @real-time 等） */
type VueCropperEmits = {
  'real-time': (data: RealTimeData) => void
  'img-load': (img: string) => void
  'img-load-error': () => void
  'crop-start': () => void
  'crop-end': () => void
}

/** 图片裁剪组件（props 透传，方法并入实例类型） */
export const VueCropper: DefineComponent<
  Record<string, unknown>,
  Record<string, unknown>,
  unknown,
  {},
  VueCropperMethods,
  ComponentOptionsMixin,
  ComponentOptionsMixin,
  VueCropperEmits,
  string
>

/** 全局插件对象（支持 app.use(VueCropper) 安装） */
declare const globalCropper: {
  version: string
  install: (app: App) => void
  VueCropper: typeof VueCropper
}

export default globalCropper
