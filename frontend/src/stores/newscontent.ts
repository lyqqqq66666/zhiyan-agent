import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useNewsContentStore = defineStore('newsContent', () => {
  const newslist = ref([
    {
      id: '',
      title: '示例新闻标题',
      summary:
        '这是一个示例新闻摘要，用于展示新闻卡片的布局和样式。实际内容会根据采集到的数据进行填充。',
      url: 'https://example.com/news/1',
      publishDate: '2023-10-01',
      publisher: '示例新闻来源',
      region: '示例地区',
      is_collected: false,
    },
  ])
  const newscontent = ref({
    title: '实例标题',
    content: '这里是文章内容',
    publish: '来源',
    country: '国家',
    date: '时间',
    images: [
      'https://picsum.photos/600/200?random=1',
      'https://picsum.photos/600/200?random=2',
      'https://picsum.photos/600/200?random=3',
    ],
  })
  function setNewsList(newContent: Array<any>) {
    newslist.value.splice(0, newslist.value.length, ...newContent)
  }
  function setNewsContent(newContent: any) {
    newscontent.value = newContent
  }
  return { newslist, newscontent, setNewsList, setNewsContent }
})
