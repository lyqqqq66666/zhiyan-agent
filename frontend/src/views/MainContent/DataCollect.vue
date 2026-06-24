<template>
  <div class="common-layout">
    <el-container class="el-container">
      <el-header class="el-header">
        <HeaderBar />
      </el-header>
      <el-main class="el-main">
        <div
          style="
            height: 100%;
            box-shadow: var(--el-border-color-light) 0px 0px 10px;
            margin: 5px 20px;
          "
          class="custom-container"
        >
          <el-splitter lazy>
            <el-splitter-panel
              :min="300"
              :size="activename === 'second' ? '34%' : '30%'"
              class="left-container"
            >
              <el-tabs v-model="activename" class="demo-tabs" :before-leave="handleTabLeave">
                <el-tab-pane label="关键词搜索" name="first" class="el-tab-item" stretch="true">
                  <div class="form-container">
                    <!-- 关键词搜索 -->

                    <el-form
                      label-width="auto"
                      style="width: 100%; max-width: 280px; margin-top: 20px; text-align: center"
                    >
                      <el-form-item label="关键词:">
                        <el-input id="keyword" v-model="formdata.keyword" />
                      </el-form-item>
                      <!-- 日期范围 -->
                      <el-form-item>
                        <fieldset class="date-range-fieldset">
                          <legend>日期范围:</legend>
                          <el-radio-group v-model="formdata.DateRange" @change="updateStartDate">
                            <el-radio label="近三天">近三天</el-radio>
                            <el-radio label="近一周">近一周</el-radio>
                            <el-radio label="近一个月">近一个月</el-radio>
                            <el-radio label="近一年">近一年</el-radio>
                          </el-radio-group>
                        </fieldset>
                      </el-form-item>

                      <!-- 日期选择 -->
                      <div class="demo-datetime-picker">
                        <el-form-item label="开始日期:">
                          {{ formdata.StartDate }}
                          <el-date-picker
                            v-model="formdata.StartDate"
                            type="date"
                            placeholder="选择日期"
                            value-format="YYYY-MM-DD"
                            @change="ClearDateRange"
                          />
                        </el-form-item>
                        <el-form-item label="结束日期:">
                          {{ formdata.EndDate }}
                          <el-date-picker
                            v-model="formdata.EndDate"
                            type="date"
                            placeholder="选择日期"
                            value-format="YYYY-MM-DD"
                            @change="ClearDateRange"
                          />
                        </el-form-item>
                      </div>

                      <!-- 地区 -->
                      <el-form-item label="地区:">
                        <el-select
                          v-model="formdata.Region"
                          placeholder="Select"
                          style="width: 240px"
                        >
                          <el-option
                            v-for="item in availableRegions"
                            :key="item.value"
                            :label="item.label"
                            :value="item.value"
                          />
                        </el-select>
                      </el-form-item>

                      <!-- 发布来源 -->
                      <el-form-item label="来源:">
                        <el-select
                          v-model="formdata.Publish"
                          placeholder="Select"
                          style="width: 240px"
                        >
                          <el-option
                            v-for="item in availablePublishers"
                            :key="item.value"
                            :label="item.label"
                            :value="item.value"
                          />
                        </el-select>
                      </el-form-item>

                      <!-- 按钮 -->
                      <el-form-item>
                        <div class="btn-row">
                          <el-button type="primary" class="form-btn" @click="submitForm">搜索</el-button>
                          <el-button class="form-btn" @click="resetDateFields">重置日期</el-button>
                          <el-button class="form-btn" @click="resetForm">重置</el-button>
                        </div>
                      </el-form-item>
                    </el-form>
                  </div>
                </el-tab-pane>
                <el-tab-pane label="爬虫智能体" name="second" stretch="true">
                  <HermesCrawlerSidebar />
                </el-tab-pane>
                <el-tab-pane label="我的知识库" name="third" stretch="true">
                  <KnowledgeBaseSidebar v-model="selectedKbId" />
                </el-tab-pane>
              </el-tabs>
            </el-splitter-panel>
            <!-- 右侧新闻列表 -->
            <el-splitter-panel :min="700">
              <div class="demo-panel" :class="{ 'demo-panel--workspace': activename !== 'first' }">
                <!-- Data Collect / Search Results -->
                <template v-if="activename === 'first'">
                  <el-button
                    type="primary"
                    plain
                    class="collect-agent-entry"
                    @click="agentDrawerVisible = true"
                  >
                    采集助手
                  </el-button>
                  <div class="NewsList">
                    <NewsCard
                      v-for="(item, index) in pagedNews"
                      :key="index"
                      :news="item"
                      @click="getnews(item.id)"
                      @bookmark="handleBookmark(item.id)"
                    />
                  </div>
                  <!-- 分页 -->
                  <div class="example-pagination-block">
                    <el-pagination
                      v-model:current-page="currentPage"
                      v-model:page-size="pageSize"
                      :page-sizes="[10, 20, 50, 100]"
                      layout="sizes, prev, pager, next, jumper"
                      :total="100"
                    />
                  </div>
                </template>

                <template v-else-if="activename === 'second'">
                  <HermesCrawlerPanel />
                </template>

                <!-- Knowledge Base Content -->
                <template v-else-if="activename === 'third'">
                  <KnowledgeBaseContent
                    :kb-id="selectedKbId"
                    @news-click="getnewsOfKb"
                    @bookmark="handleBookmark"
                  />
                </template>

                <template v-else>
                  <el-empty description="开发中..." />
                </template>
              </div>
            </el-splitter-panel>
          </el-splitter>
        </div>
      </el-main>
    </el-container>
  </div>
  <el-drawer
    v-model="drawer"
    title="正文"
    :with-header="true"
    size="80%"
    :show-close="true"
    :resizable="true"
    destroy-on-close
  >
    <div class="news-content">
      <Newscontent :news="newscontent" :newsid="newsid" />
    </div>
  </el-drawer>

  <AddToKnowledgeBaseModal
    v-model:visible="kbModalVisible"
    :news-id="currentNewsId"
    @confirm="handleKbConfirm"
  />
  <LoginPromptModal v-model:visible="loginPromptVisible" :feature-name="loginPromptFeature" />
  <ContextAgentDrawer
    v-model="agentDrawerVisible"
    title="数据采集助手"
    subtitle="我会基于当前关键词、时间、地区和来源条件，帮助你扩展检索和整理材料。"
    page-context="data_collect"
    :context-payload="agentContextPayload"
    :quick-prompts="collectPrompts"
    empty-title="数据采集助手已就绪"
    empty-description="你可以让我扩展关键词、筛选高相关材料，或建议如何收藏到知识库。"
  />
</template>

<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import HeaderBar from '@/components/HeaderBar.vue'
import NewsCard from '@/components/NewsCard.vue'
import Newscontent from '@/components/Newscontent.vue'
import AddToKnowledgeBaseModal from '@/components/AddToKnowledgeBaseModal.vue'
import HermesCrawlerPanel from '@/components/HermesCrawlerPanel.vue'
import HermesCrawlerSidebar from '@/components/HermesCrawlerSidebar.vue'
import KnowledgeBaseSidebar from './KnowledgeBaseSidebar.vue'
import KnowledgeBaseContent from './KnowledgeBaseContent.vue'
import ContextAgentDrawer from '@/components/Agent/ContextAgentDrawer.vue'
import { useNewsContentStore } from '@/stores/newscontent'
import { useKnowledgeBaseStore } from '@/stores/knowledgeBase'
import { getNewsList, getNewsContent, gethot, getCountryMap } from '@/api/news'
import { getKnowledgeBaseItemDetail } from '@/api/collection'
import { ca } from 'element-plus/es/locales.mjs'
import type { TabsPaneContext } from 'element-plus'
// import { use } from 'echarts/types/src/extension.js'

const route = useRoute()
const router = useRouter()

const todayStr = new Date().toISOString().slice(0, 10)

const activename = ref('first')
import LoginPromptModal from '@/components/LoginPromptModal.vue'
const loginPromptVisible = ref(false)
const loginPromptFeature = ref('')
const agentDrawerVisible = ref(false)

const formdata = ref({
  keyword: '',
  StartDate: '',
  EndDate: todayStr,
  DateRange: '',
  Publish: '',
  Region: '',
})

const collectPrompts = [
  '帮我扩展当前检索关键词',
  '如何筛选更高相关度的材料？',
  '把适合收藏的文章整理成知识库建议',
  '下一步适合做什么分析？',
]

// 制作分页功能
let currentPage = ref(1) // 当前页码
let pageSize = ref(10) // 每页条数
let targetArticleId = ref<number | null>(null) // 需要置顶的文章ID

const agentContextPayload = computed(() => ({
  active_tab: activename.value,
  keyword: formdata.value.keyword,
  date_range: formdata.value.DateRange,
  start_date: formdata.value.StartDate,
  end_date: formdata.value.EndDate,
  region: formdata.value.Region,
  publisher: formdata.value.Publish,
  target_article_id: targetArticleId.value,
}))

const gethotlist = async () => {
  try {
    const res = await gethot({
      group_by: 'publisher',
      top_n: pageSize.value,
      page: currentPage.value,
      page_size: 1,
    })
    // console.log('新闻列表数据:', res)
    console.log('新闻列表数据:', res.data[0].news)
    // 正确调用 setNewsList 方法
    res.data[0].news.map((item: any) => {
      item.summary = item.summary.length > 28 ? item.summary.slice(0, 28) + '...' : item.summary
      item.title = item.title.length > 28 ? item.title.slice(0, 28) + '...' : item.title
    })
    useNewsContentStore().setNewsList(res.data[0].news)

    console.log('已写入 pinia newslist:', useNewsContentStore().newslist)
  } catch (error) {
    console.error('获取新闻列表失败:', error)
  }
}
//挂载后后自动获取新闻列表
onMounted(async () => {
  // 从路由查询参数中获取数据
  let hasKeyword = false
  if (route.query.keyword) {
    formdata.value.keyword = String(route.query.keyword)
    hasKeyword = true
  }
  if (route.query.dateRange) {
    formdata.value.DateRange = String(route.query.dateRange)
    updateStartDate(String(route.query.dateRange))
  }
  if (route.query.page) {
    currentPage.value = Number(route.query.page)
  }
  if (route.query.pageSize) {
    pageSize.value = Number(route.query.pageSize)
  }
  if (route.query.articleId) {
    targetArticleId.value = Number(route.query.articleId)
  }

  // 如果有关键词则执行搜索提交，否则获取热点新闻
  if (hasKeyword) {
    submitForm()
    hasKeyword = false
  } else {
    await fetchCountryMap()
    await gethotlist()
  }
})
//使用pinia显示新闻
const { newslist, newscontent } = storeToRefs(useNewsContentStore())
console.log('pinia新闻列表:', useNewsContentStore().newslist)

const pagedNews = computed(() => {
  // const start = (currentPage.value - 1) * pageSize.value
  // const end = start + pageSize.value
  return newslist.value
})
// 发布来源选项
type Publisher = { value: string; label: string }
const publishersMap = ref<Record<string, Publisher[]>>({
  '': [{ value: '', label: '无' }],
})
const availableRegions = ref<{ value: string; label: string }[]>([{ value: '', label: '无' }])

const fetchCountryMap = async () => {
  try {
    const res = await getCountryMap()
    const map: Record<string, Publisher[]> = { '': [{ value: '', label: '无' }] }
    const resData = res.data || res

    if (Array.isArray(resData)) {
      resData.forEach((item: any) => {
        const country = item.country || '其他'
        const name = item.name
        if (!map[country]) {
          map[country] = [{ value: '', label: '无' }]
        }
        map[country].push({ value: name, label: name })
      })
    }

    publishersMap.value = map
    availableRegions.value = [
      { value: '', label: '无' },
      ...Object.keys(map).filter(k => k !== '').map(k => ({ value: k, label: k }))
    ]
  } catch (error) {
    console.error('获取国家-网站映射失败:', error)
  }
}

const availablePublishers = computed<Publisher[]>(() => {
  if (!formdata.value.Region) {
    const all = [{ value: '', label: '无' }]
    const seen = new Set([''])
    for (const [region, pubs] of Object.entries(publishersMap.value)) {
      if (region !== '') {
        pubs.forEach(p => {
          if (!seen.has(p.value)) {
            seen.add(p.value)
            all.push(p)
          }
        })
      }
    }
    return all
  }
  return publishersMap.value[formdata.value.Region] || [{ value: '', label: '无' }]
})

const resetForm = () => {
  formdata.value = {
    keyword: '',
    StartDate: '',
    EndDate: todayStr,
    DateRange: '',
    Publish: '',
    Region: '',
  }
  // 清空路由查询参数和目标文章ID
  router.push({ path: route.path })
  targetArticleId.value = null
  // 重置分页参数
  currentPage.value = 1
  pageSize.value = 10
  // 清空之前的搜索结果，重新加载热点新闻
  useNewsContentStore().setNewsList([])
  gethotlist()
}

// 仅重置日期相关字段
const resetDateFields = () => {
  formdata.value.DateRange = ''
  formdata.value.StartDate = ''
  formdata.value.EndDate = todayStr
}
function ClearDateRange() {
  formdata.value.DateRange = ''
}
// 更新开始日期：支持从 @change 回调或直接读取 formdata.value.DateRange（兼容 string）
function updateStartDate(newVal?: string | number | boolean) {
  // newVal: 当通过 @change 调用时会收到新值；否则从 formdata 里读取
  const selected = typeof newVal === 'string' ? newVal : formdata.value.DateRange

  const today = new Date()
  const todayStr = today.toISOString().slice(0, 10)

  if (!selected) {
    formdata.value.StartDate = todayStr
    return
  }

  // 选择预设范围时同时把 EndDate 重置为今天，防止自定义 EndDate 比计算出的 StartDate 还早
  formdata.value.EndDate = todayStr

  // 克隆日期，避免修改到原始 today
  const start = new Date(today)
  switch (selected) {
    case '近三天':
      start.setDate(start.getDate() - 3)
      break
    case '近一周':
      start.setDate(start.getDate() - 7)
      break
    case '近一个月':
      start.setMonth(start.getMonth() - 1)
      break
    case '近一年':
      start.setFullYear(start.getFullYear() - 1)
      break
    default:
      break
  }

  formdata.value.StartDate = start.toISOString().slice(0, 10)
  console.log('更改了日期,当前起始日期为: ' + formdata.value.StartDate)
}

//提交表单,还没写完,以后还要增加提交操作
function submitForm() {
  console.log('提交表单', formdata.value)
  getNewsList({
    keyword: formdata.value.keyword, // 关键词
    StartDate: formdata.value.StartDate, // 开始日期
    EndDate: formdata.value.EndDate, // 结束日期
    Publish: formdata.value.Publish, // 发布来源
    Region: formdata.value.Region, // 地区
    page: currentPage.value,
    page_size: pageSize.value,
  }).then((res) => {
    console.log('新闻列表数据:', res)
    // 正确调用 setNewsList 方法
    res.data.map((item: any) => {
      item.summary = item.summary.length > 28 ? item.summary.slice(0, 28) + '...' : item.summary
      item.title = item.title.length > 28 ? item.title.slice(0, 28) + '...' : item.title
    })

    // 如果有目标文章ID，则将其置顶
    if (targetArticleId.value) {
      const targetIndex = res.data.findIndex((item: any) => item.id === targetArticleId.value)
      if (targetIndex > -1) {
        const targetArticle = res.data.splice(targetIndex, 1)[0]
        res.data.unshift(targetArticle)
      }
    }

    useNewsContentStore().setNewsList(res.data)
    console.log('已写入 pinia newslist:', useNewsContentStore().newslist)
  })
}

watch([currentPage, pageSize], () => {
  // Check if any filter is active
  const hasFilter =
    formdata.value.keyword ||
    formdata.value.Region ||
    formdata.value.Publish ||
    formdata.value.StartDate

  if (!hasFilter) {
    // No filters -> Hot News pagination
    gethotlist()
  } else {
    // Filters active -> Search pagination
    submitForm()
  }
})

const drawer = ref(false)
const newsid = ref(0)
//获取新闻正文
const getnews = async (item: any) => {
  //先获取正文
  const content = await getNewsContent(item)
  console.log('点击新闻，后端返回的新闻详情内容:', content)
  newscontent.value = content.data
  drawer.value = true
  newsid.value = item
}

// Knowledge Base Modal Logic
const kbModalVisible = ref(false)
const currentNewsId = ref<number | string | null>(null)

const handleBookmark = (id: number | string) => {
  currentNewsId.value = id
  kbModalVisible.value = true
}

const handleKbConfirm = () => {
  // Update the 'is_collected' state of the news item in the current lists
  if (currentNewsId.value !== null) {
    // Find in newslist (for search results)
    const store = useNewsContentStore() // Note: useNewsContentStore is for news list

    const list = store.newslist
    const item = list.find((i: any) => i.id === currentNewsId.value)
    if (item) {
      ;(item as any).is_collected = true
    }

    // Also check local newsList if inside KB content (though usually adding from search results is the use case)
    // But if we are in KB content view, we might not need to do anything or maybe we are moving?
    // For now, updating the store list covers the main "Search" view use case.
  }
}

// KB UI Logic
const selectedKbId = ref<number | undefined>(undefined)

// Helper to handle news click from KB content (reuse logic if possible)
const getnewsOfKb = async (item: any) => {
  const itemId = Number(item.item_id || item.id)
  if (!itemId) return

  try {
    const res = await getKnowledgeBaseItemDetail(itemId)
    const detail = res.data || res
    const detailNews: any = {
      ...detail,
      id: detail.news_id || detail.id || item.id,
      title: detail.title || item.full_title || item.title,
      content: detail.clean_content || detail.content || item.content || item.summary,
      publish: detail.source_publisher || detail.source_title || item.publisher,
      date: detail.source_date || item.publishDate,
      url: detail.source_url,
      detail_url: detail.source_url,
    }
    newscontent.value = detailNews
    drawer.value = true
    newsid.value = detailNews.id || itemId
  } catch (error) {
    console.error('获取知识库条目详情失败:', error)
  }
}

const handleTabLeave = (activeName: string | number, oldActiveName: string | number) => {
  const token = localStorage.getItem('token')
  if ((activeName === 'second' || activeName === 'third') && !token) {
    loginPromptFeature.value = activeName === 'second' ? '爬虫智能体' : '我的知识库'
    loginPromptVisible.value = true
    return false
  }
  return true
}
</script>

<style scoped>
.common-layout {
  width: 100vw;
  min-height: 100vh;
}
.el-header {
  background-color: #f5f5f5; /* 测试可见效果 */
  color: #374151;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  flex-shrink: 0; /* 防止头部被压缩 */
  z-index: 100; /* 确保头部在最上层 */
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1); /* 添加阴影效果 */
}
.el-container {
  height: 100%; /* 让容器继承父级高度 */
}

.el-main {
  background-color: #e5eaf3; /* 测试可见效果 */
  overflow: hidden;
  margin-bottom: 38px;
  padding-bottom: 44px;
}
.custom-container {
  border-radius: 8px;
  background-color: #ffffff;
}
.demo-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 10px;
}
.left-container {
  text-align: center;
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: auto;
}
.demo-tabs {
  width: 100%;
  text-align: center;
  padding: 10px;
}
/* Tabs 头部整体 */
:deep(.demo-tabs .el-tabs__nav-wrap) {
  display: flex;
  justify-content: center;
}

/* 防止左右留白影响居中 */
:deep(.demo-tabs .el-tabs__nav-scroll) {
  display: flex;
  justify-content: center;
}

/* tab 本体 */
:deep(.demo-tabs .el-tabs__nav) {
  float: none; /* 必须 */
}
/* 单个 tab（点击区域） */
:deep(.demo-tabs .el-tabs__item) {
  height: 56px; /* 你想要的高度，比如 48 / 56 / 64 */
  line-height: 56px; /* 必须和 height 一致，文字才垂直居中 */
  padding: 0 18px; /* 左右撑开一点，更好看 */
}
.el-tab-item {
  padding: 20px;
  flex: 1;
  display: flex;
}
.form-container {
  font-size: 24px;
  font-weight: bold;
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-top: 2rem;
}
.custom-label {
  color: var(--el-text-color-regular);
}
.date-range-fieldset {
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  padding: 10px 15px;
}
.date-range-fieldset legend {
  font-size: 14px;
  font-weight: 500;
  color: #606266;
  padding: 0 5px;
}
.demo-panel {
  padding: 10px 10px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  position: relative;
  height: 100%;
  box-sizing: border-box;
}
.demo-panel--workspace {
  justify-content: flex-start;
  align-items: stretch;
}
.example-pagination-block {
  position: sticky;
  bottom: 0;
  background: #fff;
  text-align: center;
  z-index: 10;
  padding: 10px 0;
}
.NewsList {
  flex: 1;
  overflow-y: auto;
  width: 100%;
  box-sizing: border-box;
  position: relative;
  margin: 10px;
}
.collect-agent-entry {
  align-self: flex-end;
  margin: 4px 12px 0 0;
  box-shadow: 0 8px 18px rgba(37, 99, 235, 0.18);
}
.news-content {
  display: flex;
  align-items: center;
  flex-direction: column;
  height: 100%;
  width: 100%;
}
.btn-row {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding-bottom: 5px;
}
.form-btn {
  width: 80px;
}
</style>
