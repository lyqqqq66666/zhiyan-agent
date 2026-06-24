import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useCollectStore = defineStore('collect', () => {
  // 1. 给 ref 明确类型：它是一个数字类型的数组 number[]
  const collectIds = ref<number[]>([])

  // 2. 参数 id 已经是 number 了，这里的逻辑没问题
  const isCollected = (id: number): boolean => collectIds.value.includes(id)

  const toggleCollect = (id: number): void => {
    const index = collectIds.value.indexOf(id)
    if (index > -1) {
      collectIds.value.splice(index, 1)
    } else {
      collectIds.value.push(id)
    }
  }

  return { collectIds, isCollected, toggleCollect }
})
