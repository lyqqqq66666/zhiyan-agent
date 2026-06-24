import request from './index'
import type { AxiosRequestConfig } from 'axios'

export interface CrawlerSearchPayload {
  query: string
  conversation_id: string
  search_type?: 'auto' | 'news' | 'academic'
}

export interface CrawlerArticlePayload {
  title: string
  summary: string
  source: string
  source_url: string
  publish_date: string
  keywords: string[]
  content_preview?: string
  title_zh?: string
  authors?: string
}

export interface AddCrawlerArticlesPayload {
  articles: CrawlerArticlePayload[]
  kb_id: number
}

export interface CrawlerSourceCategory {
  name: string
  sites: string[]
  description: string
}

export interface CrawlerArticleDetail {
  title: string
  content: string
  publish?: string
  country?: string | null
  date?: string
  image_url?: string | null
  image_data?: unknown
  url: string
  is_collected?: boolean
}

export const getCrawlerSources = () => {
  return request.get('/crawler/sources', { timeout: 20000 })
}

export const crawlerSearch = (data: CrawlerSearchPayload, config?: AxiosRequestConfig) => {
  return request.post('/crawler/search', data, {
    timeout: 300000,
    ...config,
  })
}

export const getCrawlerArticleDetail = (url: string) => {
  return request.get('/crawler/article-detail', {
    params: { url },
    timeout: 300000,
  })
}

export const addToKb = (data: AddCrawlerArticlesPayload) => {
  return request.post('/crawler/add-to-kb', data, { timeout: 300000 })
}
