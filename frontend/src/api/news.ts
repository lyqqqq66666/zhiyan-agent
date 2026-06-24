import request from './index'

export const getNewsList = (data: Object) => {
  return request.get('/news/list', { params: data })
}
export const getNewsContent = (news_id: any) => {
  return request.get(`/news/detail/${news_id}`)
}

export const gethot = (item: object) => {
  return request.get('/news/hot', { params: item })
}

export const transnews = (id: number) => {
  return request.post('/news/translate', { news_id: id }, { timeout: 120000 })
}

export const translateTextToChinese = (payload: {
  title?: string
  content: string
  source_lang?: string
}) => {
  return request.post(
    '/translate/text',
    {
      title: payload.title,
      content: payload.content,
      source_lang: payload.source_lang || 'auto',
      target_lang: 'zh',
    },
    { timeout: 120000 },
  )
}

//获取网站-国家映射表
export const getCountryMap = () => {
  return request.get('/news/sites')
}
