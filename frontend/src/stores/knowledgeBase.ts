import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  createKnowledgeBase as apiCreateKb,
  addToKnowledgeBase as apiAddToKb,
  getKnowledgeBase as apiGetKb,
  deleteKnowledgeBase as apiDeleteKb,
  updateKnowledgeBase as apiUpdateKb,
} from '@/api/collection'

export interface KnowledgeBase {
  id: number
  name: string
  count: number
  description?: string
  is_default?: boolean
}

export const useKnowledgeBaseStore = defineStore('knowledgeBase', () => {
  const knowledgeBases = ref<KnowledgeBase[]>([])

  const fetchKnowledgeBases = async () => {
    try {
      const res = await apiGetKb()
      console.log('Fetched Knowledge Bases:', res)
      // Assuming res.data is the array of knowledge bases
      // Adjust the property access based on actual API response structure
      // Example: res.data might be the array directly, or res.data.list
      const list = Array.isArray(res.data) ? res.data : []

      knowledgeBases.value = list.map((item: any) => ({
        id: item.id || item.knowledge_base_id, // Adjust based on API
        name: item.name,
        count: item.item_count || item.count || 0,
        description: item.description,
        is_default: item.is_default,
      }))
    } catch (error) {
      console.error('Failed to fetch knowledge bases:', error)
    }
  }

  const addKnowledgeBase = async (name: string) => {
    try {
      const res = await apiCreateKb(name, '', false)
      console.log('Created KB:', res)

      // Refresh the list after creation to get the new item with its real ID
      await fetchKnowledgeBases()

      // Optionally return logic if needed, but the list update is primary
      return res
    } catch (error) {
      console.error('Failed to create knowledge base:', error)
      throw error
    }
  }

  const addToKnowledgeBase = async (kbId: number, newsId: number | string) => {
    try {
      // Ensure newsId is a number as per API definition
      const nId = typeof newsId === 'string' ? parseInt(newsId, 10) : newsId
      if (isNaN(nId)) {
        throw new Error('Invalid news ID')
      }

      await apiAddToKb(nId, kbId)

      const kb = knowledgeBases.value.find((k) => k.id === kbId)
      if (kb) {
        kb.count++
        console.log(`Added news ${newsId} to knowledge base ${kbId}`)
      }
    } catch (error) {
      console.error('Failed to add to knowledge base:', error)
      throw error
    }
  }

  const deleteKnowledgeBase = async (kbId: number) => {
    try {
      await apiDeleteKb(kbId)
      await fetchKnowledgeBases()
    } catch (error) {
      console.error('Failed to delete kb:', error)
      throw error
    }
  }

  const renameKnowledgeBase = async (kbId: number, name: string, description: string = '') => {
    try {
      // Find current KB to preserve other fields if needed (like is_default)
      const kb = knowledgeBases.value.find((k) => k.id === kbId)
      const isDefault = kb?.is_default || false
      const currentDesc = description || kb?.description || '' // Use passed description or current

      await apiUpdateKb(kbId, name, currentDesc, isDefault)
      await fetchKnowledgeBases()
    } catch (error) {
      console.error('Failed to update kb:', error)
      throw error
    }
  }

  return {
    knowledgeBases,
    fetchKnowledgeBases,
    addKnowledgeBase,
    addToKnowledgeBase,
    deleteKnowledgeBase,
    renameKnowledgeBase,
  }
})
