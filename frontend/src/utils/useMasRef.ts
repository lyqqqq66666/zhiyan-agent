import { tr } from 'element-plus/es/locales.mjs'
import { customRef } from 'vue'
export default function (initValue: any, delay: number) {
  let timeout: number
  let value = initValue
  let message = customRef((track, trigger) => {
    return {
      get() {
        track()
        return value
      },
      set(newval: any) {
        clearTimeout(timeout)
        timeout = setTimeout(() => {
          value = newval
          trigger()
        }, delay)
      },
    }
  })
  return message
}
