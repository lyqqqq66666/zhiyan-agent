<template>
  <div class="content">
    <!-- 新闻内容区域 -->
    <template v-if="newsData">
      <div class="title">{{ newsData.title }}</div>
      <div class="info">
        <span class="info-span" id="publish"
          >来源: {{ newsData.publish || newsData.name || newsData.source }}</span
        >
        <span class="info-span" id="date"
          >发布时间: {{ newsData.date || newsData.publish_time }}</span
        >
      </div>

      <div class="newsurl">
        原文链接:
        <a :href="newsData.url || newsData.detail_url" target="_blank">{{
          newsData.url || newsData.detail_url
        }}</a>
      </div>

      <div class="tips">
        <div @click="clicktranslate" class="translate-btn">翻译</div>
      </div>

      <div class="main" :class="{ 'is-translating': ifShow }">
        <!-- 原文部分 -->
        <div class="article-column original-column">
          <div v-if="ifShow && translatedContent" class="column-header">原文</div>
          <div class="article-content" v-html="renderedContent"></div>
        </div>

        <!-- 译文部分 -->
        <div class="article-column translate-column" v-if="ifShow">
          <div v-if="translatedContent" class="column-header">译文</div>
          <div v-if="translatedContent" class="tran-title">{{ translatedTitle }}</div>
          <div
            v-if="translatedContent"
            class="article-content"
            v-html="renderedTranslatedContent"
          ></div>

          <!-- 加载提示 -->
          <div v-if="!translatedContent && isLoadingTranslation" class="loading-tips">
            正在获取翻译结果，请稍候...
          </div>

          <!-- 错误提示 -->
          <div
            v-if="!translatedContent && !isLoadingTranslation && translationError"
            class="loading-tips"
            style="color: #f56c6c"
          >
            获取翻译失败，请稍后重试。
          </div>
        </div>
      </div>

      <!-- <el-divider /> -->

      <!-- 图片信息 -->
      <!-- <div class="debug-section">
        <h3>图片信息</h3>
        <el-table :data="parsedImageData" style="width: 100%" border>
          <el-table-column prop="index" label="序号" width="60" align="center" />
          <el-table-column label="图片" width="120" align="center">
            <template #default="scope">
              <el-image
                :src="scope.row.url"
                style="width: 80px; height: 80px"
                fit="contain"
                :preview-src-list="[scope.row.url]"
                preview-teleported
              />
            </template>
          </el-table-column>
          <el-table-column prop="position" label="Position" width="100" align="center" />
          <el-table-column label="尺寸" width="120" align="center">
            <template #default="scope">
              {{ scope.row.width || 'auto' }} x {{ scope.row.height || 'auto' }}
            </template>
          </el-table-column>
          <el-table-column prop="actual_size_source" label="尺寸来源" width="100" align="center" />
          <el-table-column prop="url" label="URL" />
        </el-table>
      </div> -->

      <el-divider />

      <!-- 调试信息 -->
      <!-- <div class="debug-section" style="width: 100%">
        <h3>调试信息</h3>
        <el-collapse>
          <el-collapse-item title="原始文本 (content)">
            <pre class="debug-pre">{{ newsData.content || newsData.content_text_clean }}</pre>
          </el-collapse-item>
          <el-collapse-item title="原始JSON数据">
            <pre class="debug-pre">{{ JSON.stringify(newsData, null, 2) }}</pre>
          </el-collapse-item>
        </el-collapse>
      </div> -->
    </template>
    <template v-else>
      <el-empty description="暂无新闻数据，请输入ID并加载" />
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { transnews } from '@/api/news'

interface News {
  id?: number
  title?: string
  date?: string
  publish?: string
  country?: string
  images?: string[]
  content?: string
  url?: string
}

const props = defineProps<{
  news: News
  newsid: number
}>()

const newsData = ref<any>(null)

// 监听从父组件传来的 news 数据（DataCollect列表点击直接传入的数据）
watch(
  () => props.news,
  (newVal) => {
    if (newVal && Object.keys(newVal).length > 0) {
      newsData.value = newVal
    }
  },
  { immediate: true, deep: true },
)

// 解析图片数据，因为真实 API 返回的是字符串格式的 JSON 数组
const parsedImageData = computed(() => {
  if (!newsData.value || !newsData.value.image_data) return []
  if (typeof newsData.value.image_data === 'string') {
    try {
      return JSON.parse(newsData.value.image_data)
    } catch {
      return []
    }
  }
  return newsData.value.image_data
})

// 核心渲染逻辑
const renderedContent = computed(() => {
  if (!newsData.value) return ''

  let text = newsData.value.content || newsData.value.content_text_clean || ''
  const imageData = parsedImageData.value || []

  const getImgTag = (url: string, imgObj: any = {}) => {
    const w = imgObj.width || ''
    const h = imgObj.height || ''
    const alt = imgObj.alt || ''
    const style =
      'max-width: 100%; height: auto; display: block; margin: 30px auto; border-radius: 4px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);'
    return `<img src="${url}" width="${w}" height="${h}" alt="${alt}" style="${style}">`
  }

  // 找到并移除所有的[图片: URL]标签，同时记下已经处理的 URL
  text = text.replace(
    /\[图片:\s*(.*?)\s*(?:\((.*?)\))?(?:\s*-\s*(.*?))?\]/g,
    (match: string, url: string) => {
      const imgObj = imageData.find((img: any) => img.url === url) || {}
      imgObj.handled = true
      return getImgTag(url, imgObj)
    },
  )

  // 遍历 imageData 如果有对应的 url 直接内嵌在正文文字里，我们将它替换掉防止暴露纯文本
  imageData.forEach((img: any) => {
    if (!img.handled && img.url && text.includes(img.url)) {
      text = text.replace(img.url, getImgTag(img.url, img))
      img.handled = true
    }
  })

  // 还有些图片没有任何标记直接留在正文里的 (裸露的 http://...jpg 形式)，正则替换它们
  // 我们使用替换函数：前后留白，保证只匹配独立的 URL
  text = text.replace(
    /(^|\s)(https?:\/\/[^\s<"']+?\.(?:jpe?g|png|gif|webp|bmp))(\s|$)/gi,
    (match: string, p1: string, url: string, p2: string) => {
      return `${p1}${getImgTag(url)}${p2}`
    },
  )

  // 如果某些 image_data 通过计算出了 position，且我们通过前面的策略依然没有找到它，
  // 我们就按 position 强行从后往前插
  const unhandledImages = imageData.filter(
    (img: any) => !img.handled && typeof img.position === 'number',
  )
  if (unhandledImages.length > 0) {
    const sortedImages = unhandledImages.sort((a: any, b: any) => b.position - a.position)
    for (const img of sortedImages) {
      const pos = Math.min(img.position, text.length)
      text = text.substring(0, pos) + getImgTag(img.url, img) + text.substring(pos)
    }
  }

  // 最后统一处理换行
  text = text.replace(/\n{3,}/g, '\n\n')
  const paragraphs = text.split('\n\n').filter((p: string) => p.trim())

  return paragraphs
    .map((p: string) => {
      // 移除段首的空白字符（包括全角空格 \u3000 等），避免与 css 的 text-indent: 2em 叠加导致双重缩进
      const cleanP = p.replace(/^\s+/, '')
      // 内部的单换行替换为 <br>
      return `<p>${cleanP.replace(/\n/g, '<br>')}</p>`
    })
    .join('')
})

const translatedContent = ref('')
const translatedTitle = ref('')
const ifShow = ref(false)
const isLoadingTranslation = ref(false)
const translationError = ref(false)

const renderedTranslatedContent = computed(() => {
  if (!translatedContent.value) return ''
  let text = translatedContent.value
  text = text.replace(/\n{3,}/g, '\n\n')
  const paragraphs = text.split('\n\n').filter((p: string) => p.trim())
  return paragraphs
    .map((p: string) => {
      const cleanP = p.replace(/^\s+/, '')
      return `<p>${cleanP.replace(/\n/g, '<br>')}</p>`
    })
    .join('')
})

const clicktranslate = () => {
  ifShow.value = !ifShow.value

  // 兼容不同的字段来获取正确的 ID
  const targetId = newsData.value?.id || newsData.value?.news_id || props.newsid

  // 如果已显示，且存在有效 ID
  if (ifShow.value && targetId) {
    if (translatedContent.value) return // 已经缓存了翻译内容避免重复请求
    isLoadingTranslation.value = true
    translationError.value = false
    transnews(targetId)
      .then((response: any) => {
        const resData = response.data || response
        translatedTitle.value = resData.data?.translated_title || resData.translated_title || ''
        translatedContent.value =
          resData.data?.translated_content || resData.translated_content || ''

        if (!translatedContent.value) {
          translationError.value = true
        }
      })
      .catch((error: any) => {
        console.error('翻译失败:', error)
        translationError.value = true
      })
      .finally(() => {
        isLoadingTranslation.value = false
      })
  } else if (ifShow.value && !targetId) {
    console.error('翻译功能缺少新闻 ID', newsData.value, props)
  }
}
</script>

<style scoped>
.content {
  width: 100%;
  display: flex;
  flex-direction: column;
  padding: 0 20px;
  box-sizing: border-box;
}
.title {
  font-size: 1.8em;
  font-weight: bold;
  color: #333;
  margin-bottom: 20px;
  text-align: center;
}
.info {
  margin-bottom: 20px;
  width: 100%;
  color: #666;
  display: flex;
  justify-content: center;
  gap: 30px;
}
.info-span {
  font-size: 0.95em;
  color: #666;
}
.newsurl {
  text-align: center;
  margin-bottom: 20px;
  font-size: 0.9em;
}
.newsurl a {
  color: #409eff;
  text-decoration: none;
}
.newsurl a:hover {
  text-decoration: underline;
}
.tips {
  font-size: 0.9em;
  color: #999;
  margin-bottom: 20px;
  text-align: right;
  cursor: pointer;
  width: 100%;
}
.translate-btn {
  display: inline-block;
  padding: 5px 10px;
}
.translate-btn:hover {
  color: #409eff;
  text-decoration: underline;
}
.main {
  width: 100%;
  max-width: 900px;
  margin: 0 auto;
  transition: all 0.3s ease;
}
.main.is-translating {
  max-width: 1400px;
  display: flex;
  gap: 40px;
  align-items: flex-start;
}
.article-column {
  flex: 1;
  width: 100%;
  min-width: 0;
}
.column-header {
  font-size: 1.2em;
  font-weight: bold;
  text-align: center;
  margin-bottom: 20px;
  color: #409eff;
  border-bottom: 2px solid #ebeeee;
  padding-bottom: 10px;
}
.loading-tips {
  width: 100%;
  text-align: center;
  margin: 40px 0;
  color: #909399;
  font-size: 1.1em;
}
.article-content {
  color: #333;
  line-height: 1.8;
  font-size: 1.1em;
  margin-bottom: 40px;
  word-wrap: break-word;
}
.article-content :deep(p) {
  margin-bottom: 1em;
  text-indent: 2em;
}
.article-content :deep(img) {
  text-indent: 0;
}
.tran-title {
  font-size: 1.6em;
  font-weight: bold;
  color: #333;
  margin-bottom: 20px;
  text-align: center;
}
.debug-section {
  width: 100%;
  margin: 20px 0;
}
.debug-section h3 {
  margin-bottom: 15px;
  color: #303133;
  border-left: 4px solid #409eff;
  padding-left: 10px;
}
.debug-pre {
  background: #f5f5f5;
  padding: 15px;
  border-radius: 4px;
  overflow-x: auto;
  white-space: pre-wrap;
  word-wrap: break-word;
  font-size: 0.9em;
  font-family: source-code-pro, Menlo, Monaco, Consolas, 'Courier New', monospace;
}
</style>
