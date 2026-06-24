<template>
  <div class="article-page">
    <header class="article-header">
      <div>
        <div class="article-eyebrow">文献详情</div>
        <h1>文章阅读窗口</h1>
      </div>
      <div class="header-actions">
        <el-button plain @click="sendToWorkspace('interpret')">在工作台中解读</el-button>
        <el-button type="primary" plain @click="sendToWorkspace('translate')">在工作台中翻译</el-button>
        <el-button plain @click="goBack">关闭窗口</el-button>
      </div>
    </header>

    <main class="article-content">
      <div v-if="loading" class="article-state">正在加载文章内容...</div>
      <div v-else-if="errorText" class="article-state error">{{ errorText }}</div>
      <Newscontent v-else-if="newsId" :news="news" :newsid="newsId" />
      <div v-else class="knowledge-item-preview">
        <h2>{{ news.title || '未命名条目' }}</h2>
        <div class="knowledge-item-meta">
          <span>{{ news.source_publisher || news.source || '未知来源' }}</span>
          <span>{{ news.source_date || news.date || '未知日期' }}</span>
        </div>
        <pre class="knowledge-item-content">{{ news.clean_content || news.content || '暂无内容' }}</pre>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { getNewsContent } from '@/api/news'
import { getKnowledgeBaseItemDetail } from '@/api/collection'
import Newscontent from '@/components/Newscontent.vue'

const route = useRoute()
const articleId = Number(route.params.id || 0)
const newsId = Number(route.query.news_id || 0)
const itemId = Number(route.query.item_id || 0)
const loading = ref(true)
const news = ref<any>({})
const errorText = ref('')

const goBack = () => {
  window.close()
}

const sendToWorkspace = (action: 'interpret' | 'translate') => {
  const payload = {
    source: 'article-preview',
    action,
    article: {
      id: newsId || itemId || articleId,
      news_id: news.value?.news_id || newsId || undefined,
      item_id: news.value?.item_id || itemId || undefined,
      title: news.value?.title,
      source: news.value?.publish || news.value?.name || news.value?.source,
      publisher: news.value?.publish || news.value?.name || news.value?.source,
      publishDate: news.value?.date || news.value?.publish_time,
      date: news.value?.date || news.value?.publish_time,
      language: news.value?.language,
      source_type: news.value?.source_type,
      content: news.value?.clean_content || news.value?.content || '',
    },
  }

  if (window.opener && !window.opener.closed) {
    window.opener.postMessage(payload, window.location.origin)
    ElMessage.success(action === 'translate' ? '已发送到工作台执行翻译' : '已发送到工作台执行解读')
    return
  }

  ElMessage.info('没有检测到工作台窗口，请回到工作台手动操作')
}

onMounted(async () => {
  if (!articleId && !itemId && !newsId) {
    loading.value = false
    errorText.value = '文章编号无效'
    return
  }
  try {
    if (newsId) {
      const res = await getNewsContent(newsId)
      news.value = res.data || res
    } else if (itemId) {
      const res: any = await getKnowledgeBaseItemDetail(itemId)
      news.value = res.data || res
    }
  } catch (error) {
    console.error('Load article failed:', error)
    errorText.value = '加载文章失败，请稍后重试'
    ElMessage.error(errorText.value)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.article-page {
  min-height: 100vh;
  background: linear-gradient(180deg, #f3f8ff 0%, #eef4fb 100%);
  padding: 20px;
  box-sizing: border-box;
}

.article-header {
  max-width: 1180px;
  margin: 0 auto 16px;
  padding: 16px 18px;
  border: 1px solid #dce7f7;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.95);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.article-eyebrow {
  color: #5a7fbd;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.article-header h1 {
  margin: 6px 0 0;
  color: #1b2a44;
  font-size: 24px;
}

.article-content {
  max-width: 1180px;
  margin: 0 auto;
  border: 1px solid #dce7f7;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.96);
  padding: 18px;
  min-height: 70vh;
}

.article-state {
  color: #5e7494;
  font-size: 14px;
}

.article-state.error {
  color: #c24141;
}

.knowledge-item-preview h2 {
  margin: 0 0 10px;
  color: #1b2a44;
  font-size: 22px;
}

.knowledge-item-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 16px;
  color: #6b7f9c;
  font-size: 13px;
}

.knowledge-item-content {
  margin: 0;
  white-space: pre-wrap;
  font-family: inherit;
  line-height: 1.8;
  color: #22324d;
}
</style>
