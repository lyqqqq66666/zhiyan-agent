import request from '../index'

// 首页搜索
export const getSearchSuggest = async(query: string, limit: number) => {
  const res = await request.get('/news/suggest', {
    params: {
      query,
      limit
    }
  })
  return res
}
