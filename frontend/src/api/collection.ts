import request from './index'
//创建知识库
export const createKnowledgeBase = (name: string, description: string, is_default: boolean) => {
  return request.post('/knowledge-base', { name, description, is_default })
}

//获取知识库
export const getKnowledgeBase = () => {
  return request.get('/knowledge-base', { timeout: 20000 })
}

//添加新闻到知识库
export const addToKnowledgeBase = (news_id: number, knowledge_base_id: number) => {
  return request.post('/collect-news', { news_id, knowledge_base_id })
}

//获取知识库里的新闻
export const getKnowledgeBaseNews = (
  knowledge_base_id: number,
  page: number,
  page_size: number,
) => {
  return request.get('/knowledge-item', { params: { knowledge_base_id, page, page_size } })
}

// 获取知识库条目详情（兼容上传文件和收藏新闻）
export const getKnowledgeBaseItemDetail = (item_id: number) => {
  return request.get(`/knowledge-item/${item_id}`, { timeout: 30000 })
}

//删除知识库
export const deleteKnowledgeBase = (kb_id: number) => {
  return request.delete(`/knowledge-base/${kb_id}`)
}

//删除知识库条目,
export const deleteKnowledgeBaseItem = (item_id: number) => {
  return request.delete(`/knowledge-item/${item_id}`)
}

//批量移动知识库条目到其他知识库
export const moveKnowledgeBaseItems = (item: any) => {
  return request.post(`/knowledge-items/batch-move`, item)
}

//批量删除,需要item结构:{
//     "source_knowledge_base_id": 0,
//     "item_ids": [
//         0
//     ]
// }
export const deleteKnowledgeBaseItems = (item: any) => {
  return request.post(`/knowledge-items/batch-delete`, item)
}

//更新知识库
export const updateKnowledgeBase = (
  kb_id: number,
  name: string,
  description: string,
  is_default: boolean,
) => {
  return request.put(`/knowledge-base/${kb_id}`, { name, description, is_default })
}

//删除知识库内的新闻

export const deleteKnowledgeBaseNews = (item_id: number) => {
  return request.delete(`/knowledge-item/${item_id}`)
}

//上传文件到知识库

export const uploadFileToKnowledgeBase = (file: File, knowledge_base_id: number) => {
  const formData = new FormData()
  formData.append('file', file, file.name)
  return request.post('/v1/upload-file', formData, {
    params: { knowledge_base_id },
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })
}
