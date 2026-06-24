import fs from 'fs'
import path from 'path'
import { Plugin, ViteDevServer } from 'vite'

export default function autoRoutePlugin() {
  const viewsPath = path.resolve(__dirname, 'src/views')
  const routeFilePath = path.resolve(__dirname, 'src/router/auto-routes.ts')

  // 核心功能：扫描目录并生成路由代码
  const generateRoutes = () => {
    // 读取 views 文件夹下的所有 .vue 文件
    const files = fs.readdirSync(viewsPath)

    const routes = files
      .filter((file) => file.endsWith('.vue'))
      .map((file) => {
        const name = file.replace('.vue', '')
        const pathName = name.toLowerCase() === 'home' ? '/' : `/${name.toLowerCase()}`
        // 生成路由对象字符串
        return `{
    path: '${pathName}',
    name: '${name}',
    component: () => import('@/views/${file}')
  }`
      })

    const content = `// 此文件由 Vite 插件自动生成，请勿手动修改
export const autoRoutes = [
  ${routes.join(',\n  ')}
];`

    fs.writeFileSync(routeFilePath, content)
    console.log('✅ 路由已自动更新')
  }

  return {
    name: 'vite-plugin-auto-route',

    // 1. 开发服务器启动时执行
    buildStart() {
      generateRoutes()
    },

    // 2. 监听文件变化
    configureServer(server: ViteDevServer) {
      server.watcher.add(viewsPath)
      server.watcher.on('add', (file) => {
        if (file.includes('src/views') && file.endsWith('.vue')) {
          generateRoutes()
        }
      })
      server.watcher.on('unlink', (file) => {
        if (file.includes('src/views') && file.endsWith('.vue')) {
          generateRoutes()
        }
      })
    },
  }
}
