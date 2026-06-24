/// <reference types="vite/client" />

// Add Vue SFC module declarations so TypeScript treats imported .vue files correctly
declare module '*.vue' {
  import { DefineComponent } from 'vue'
  const component: DefineComponent<{}, {}, any>
  export default component
}
