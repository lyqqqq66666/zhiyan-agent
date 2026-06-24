<template>
  <div class="kb-content-container">
    <div v-if="currentKb" class="kb-header">
      <!-- 普通模式 header -->
      <template v-if="!batchMode">
        <div class="header-left">
          <h2 class="kb-title">{{ currentKb.name }}</h2>
          <el-tag type="info" round>数量: {{ total }}</el-tag>
        </div>
        <div class="header-right">
          <el-button type="primary" plain @click="agentDrawerVisible = true">知识库精读</el-button>
          <el-button @click="handleUpload">上传本地文件</el-button>
          <el-button @click="enterBatchMode">批量操作</el-button>
        </div>
      </template>

      <!-- 批量操作模式 header -->
      <template v-else>
        <div class="header-left">
          <h2 class="kb-title">{{ currentKb.name }}</h2>
          <el-tag type="warning" round>已选: {{ selectedIds.length }}</el-tag>
        </div>
        <div class="header-right">
          <el-button
            type="danger"
            :disabled="selectedIds.length === 0"
            :loading="deleting"
            @click="handleBatchDelete"
          >
            删除
          </el-button>
          <el-button
            :disabled="selectedIds.length === 0"
            @click="openMoveDialog"
          >
            移动至...
          </el-button>
          <el-button @click="exitBatchMode">返回</el-button>
        </div>
      </template>
    </div>

    <!-- 移动至弹窗 -->
    <el-dialog
      v-model="moveDialogVisible"
      title="移动至知识库"
      width="400px"
      align-center
      :close-on-click-modal="true"
      class="custom-dialog"
    >
      <div class="move-dialog-body">
        <p class="move-hint">请选择目标知识库（共选中 {{ selectedIds.length }} 篇）</p>
        <el-radio-group v-model="targetKbId" class="kb-radio-group">
          <el-radio
            v-for="kb in otherKnowledgeBases"
            :key="kb.id"
            :value="kb.id"
            class="kb-radio-item"
          >
            {{ kb.name || `知识库 ${kb.id}` }}
          </el-radio>
        </el-radio-group>
        <el-empty v-if="otherKnowledgeBases.length === 0" description="没有其他知识库可选" />
      </div>
      <template #footer>
        <el-button @click="moveDialogVisible = false">取消</el-button>
        <el-button
          type="primary"
          :disabled="targetKbId === undefined"
          :loading="moving"
          @click="handleBatchMove"
        >
          确定
        </el-button>
      </template>
    </el-dialog>

    <!-- 删除确认弹窗 -->
    <el-dialog
      v-model="deleteDialogVisible"
      title="批量删除"
      width="380px"
      align-center
      :close-on-click-modal="true"
      class="custom-dialog"
    >
      <div class="delete-dialog-body">
        <p class="delete-hint">确定要删除选中的 <strong>{{ selectedIds.length }}</strong> 篇文章吗？此操作不可恢复。</p>
      </div>
      <template #footer>
        <el-button @click="deleteDialogVisible = false">取消</el-button>
        <el-button
          type="danger"
          :loading="deleting"
          @click="confirmDelete"
        >
          确定删除
        </el-button>
      </template>
    </el-dialog>

    <div class="news-list" v-loading="loading">
      <el-empty v-if="!loading && newsList.length === 0" description="暂无数据" />

      <!-- 批量模式：带复选框的卡片 -->
      <template v-if="batchMode">
        <div
          v-for="(item, index) in newsList"
          :key="item.id || index"
          class="selectable-card"
          :class="{ selected: selectedIds.includes(item.item_id) }"
          @click="toggleSelect(item.item_id)"
        >
          <el-checkbox
            :model-value="selectedIds.includes(item.item_id)"
            class="card-checkbox"
            @click.stop
            @change="toggleSelect(item.item_id)"
          />
          <NewsCard
            :news="item"
            :show-source="true"
            style="flex: 1; pointer-events: none"
          />
        </div>
      </template>

      <!-- 普通模式：正常卡片 -->
      <template v-else>
        <NewsCard
          v-for="(item, index) in newsList"
          :key="item.id || index"
          :news="item"
          :show-source="true"
          @click="handleNewsClick(item)"
          @bookmark="handleBookmark(item.id)"
        />
      </template>
    </div>

    <!-- Pagination -->
    <div class="example-pagination-block" v-if="total > 0">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :page-sizes="[10, 20, 50, 100]"
        layout="sizes, prev, pager, next, jumper"
        :total="total"
        @size-change="handleSizeChange"
        @current-change="handlePageChange"
      />
    </div>

    <UploadFileModal
      v-model:visible="uploadModalVisible"
      :kb-id="kbId"
      @success="onUploadSuccess"
    />

    <ContextAgentDrawer
      v-model="agentDrawerVisible"
      title="知识库精读助手"
      :subtitle="agentSubtitle"
      page-context="knowledge_base"
      :context-payload="agentContextPayload"
      :quick-prompts="knowledgeBasePrompts"
      empty-title="知识库精读已就绪"
      empty-description="我会围绕当前知识库回答，帮助你总结主题、提炼观点、寻找争议并推荐分析方法。"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { useKnowledgeBaseStore } from '@/stores/knowledgeBase'
import { getKnowledgeBaseNews, deleteKnowledgeBaseItems, moveKnowledgeBaseItems } from '@/api/collection'
import NewsCard from '@/components/NewsCard.vue'
import UploadFileModal from '@/components/UploadFileModal.vue'
import ContextAgentDrawer from '@/components/Agent/ContextAgentDrawer.vue'
import { storeToRefs } from 'pinia'
import { ElMessage, ElMessageBox } from 'element-plus'

// Props
const props = defineProps<{
  kbId: number | undefined
}>()

const emit = defineEmits(['news-click', 'bookmark'])

// Store
const store = useKnowledgeBaseStore()
const { knowledgeBases } = storeToRefs(store)

const currentKb = computed(() => knowledgeBases.value.find((k) => k.id === props.kbId))

const agentDrawerVisible = ref(false)
const knowledgeBasePrompts = [
  '总结这个知识库的核心观点',
  '找出这批材料中的主要争议点',
  '生成文献综述提纲',
  '推荐适合的分析方法',
]
const agentSubtitle = computed(() =>
  currentKb.value
    ? `已接入：${currentKb.value.name || `知识库 ${props.kbId}`} · ${total.value} 篇`
    : '请选择一个知识库后开始精读',
)
const agentContextPayload = computed(() => ({
  knowledge_base_id: props.kbId,
  selected_ids: selectedIds.value,
  knowledge_base_name: currentKb.value?.name,
}))

// State
const loading = ref(false)
const newsList = ref<any[]>([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)

// 删除对话框状态
const deleteDialogVisible = ref(false)
const batchMode = ref(false)
const selectedIds = ref<number[]>([])
const deleting = ref(false)

// 移动对话框状态
const moveDialogVisible = ref(false)
const targetKbId = ref<number | undefined>(undefined)
const moving = ref(false)

// 其他知识库（排除当前）
const otherKnowledgeBases = computed(() =>
  knowledgeBases.value.filter((kb) => kb.id !== props.kbId)
)

// Fetch Data
const fetchData = async () => {
  if (!props.kbId) return

  loading.value = true
  try {
    const res = (await getKnowledgeBaseNews(props.kbId, currentPage.value, pageSize.value)) as any
    console.log('KB News Data:', res)
    if (res && res.data) {
      if (Array.isArray(res.data)) {
        newsList.value = res.data
        total.value = res.total || res.data.length
      } else {
        newsList.value = res.data.list || res.data.news || []
        total.value = res.data.total || 0
      }

      newsList.value = newsList.value.map((item: any) => {
        const contentPreview = item.clean_content || item.content || item.summary || ''
        const sourceType = item.source_type || item.file_type
        return {
          ...item,
          item_id: item.item_id || item.id, // 知识库条目 id（用于删除）
          id: item.news_id || item.id,
          full_title: item.title,
          title:
            item.title && item.title.length > 28 ? item.title.slice(0, 28) + '...' : item.title,
          summary:
            contentPreview && contentPreview.length > 90
              ? contentPreview.slice(0, 90) + '...'
              : contentPreview,
          publishDate: item.source_date || '未知日期',
          publisher: item.source_publisher || '未知来源',
          region: item.region || item.country || '未知地区',
          file_type: sourceType === 'news' ? 'news' : sourceType || 'upload',
          is_collected: true,
        }
      })
    }
  } catch (error) {
    console.error('Failed to fetch KB news:', error)
    newsList.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

// 批量操作逻辑（需在 watch 之前定义）
const enterBatchMode = () => {
  batchMode.value = true
  selectedIds.value = []
}

const exitBatchMode = () => {
  batchMode.value = false
  selectedIds.value = []
}

// Watchers
watch(
  () => props.kbId,
  () => {
    currentPage.value = 1
    exitBatchMode()
    fetchData()
  },
  { immediate: true },
)

const handleSizeChange = () => {
  currentPage.value = 1
  fetchData()
}

const handlePageChange = () => {
  fetchData()
}

const handleNewsClick = (item: any) => {
  emit('news-click', item)
}

const handleBookmark = (id: number) => {
  emit('bookmark', id)
}

// Upload
const uploadModalVisible = ref(false)

const handleUpload = () => {
  uploadModalVisible.value = true
}

const onUploadSuccess = () => {
  fetchData()
}

const toggleSelect = (itemId: number) => {
  const idx = selectedIds.value.indexOf(itemId)
  if (idx === -1) {
    selectedIds.value.push(itemId)
  } else {
    selectedIds.value.splice(idx, 1)
  }
}

const handleBatchDelete = () => {
  if (selectedIds.value.length === 0) return
  deleteDialogVisible.value = true
}

const confirmDelete = async () => {
  deleting.value = true
  try {
    await deleteKnowledgeBaseItems({
      source_knowledge_base_id: props.kbId,
      item_ids: selectedIds.value,
    })
    ElMessage.success(`已删除 ${selectedIds.value.length} 篇文章`)
    deleteDialogVisible.value = false
    exitBatchMode()
    await store.fetchKnowledgeBases() // 刷新侧边栏数量
    fetchData()
  } catch (e) {
    ElMessage.error('删除失败，请重试')
  } finally {
    deleting.value = false
  }
}

// 移动逻辑
const openMoveDialog = () => {
  targetKbId.value = undefined
  moveDialogVisible.value = true
}

const handleBatchMove = async () => {
  if (targetKbId.value === undefined || selectedIds.value.length === 0) return
  moving.value = true
  try {
    await moveKnowledgeBaseItems({
      source_knowledge_base_id: props.kbId,
      target_knowledge_base_id: targetKbId.value,
      item_ids: selectedIds.value,
    })
    ElMessage.success(`已移动 ${selectedIds.value.length} 篇文章`)
    moveDialogVisible.value = false
    exitBatchMode()
    await store.fetchKnowledgeBases() // 刷新侧边栏数量
    fetchData()
  } catch (e) {
    ElMessage.error('移动失败，请重试')
  } finally {
    moving.value = false
  }
}
</script>

<style scoped>
.kb-content-container {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  padding: 10px;
}

.kb-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 10px 20px;
  border-bottom: 1px solid #ebeef5;
  margin-bottom: 10px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 15px;
}

.kb-title {
  margin: 0;
  font-size: 24px;
  font-weight: bold;
  color: #303133;
}

.news-list {
  flex: 1;
  overflow-y: auto;
  padding: 10px;
}

/* 批量选择卡片 */
.selectable-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  cursor: pointer;
  border-radius: 8px;
  border: 2px solid transparent;
  padding: 4px;
  transition: border-color 0.2s, background 0.2s;
  margin-bottom: 8px;
}

.selectable-card:hover {
  background: #f5f7fa;
}

.selectable-card.selected {
  border-color: #409eff;
  background: #ecf5ff;
}

.card-checkbox {
  margin-top: 20px;
  flex-shrink: 0;
}

.example-pagination-block {
  position: sticky;
  bottom: 0;
  background: #fff;
  text-align: center;
  z-index: 10;
  padding: 10px 0;
  border-top: 1px solid #ebeef5;
}

/* 移动至弹窗 */
.move-dialog-body {
  padding: 4px 0;
}
.move-hint {
  color: #303133;
  font-size: 14px;
  margin-bottom: 16px;
}
.kb-radio-group {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.kb-radio-item {
  color: #303133;
  font-size: 14px;
  padding: 10px 12px;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  transition: border-color 0.2s, background 0.2s;
  width: 100%;
}
.kb-radio-item:hover {
  border-color: #409eff;
  background: #ecf5ff;
}

/* 删除确认弹窗 */
.delete-dialog-body {
  padding: 8px 0;
}
.delete-hint {
  color: #303133;
  font-size: 15px;
  line-height: 1.6;
}
.delete-hint strong {
  color: #f56c6c;
}
</style>

<!-- 全局样式：修复弹窗背景/字色/居中 -->
<style>
.custom-dialog .el-dialog {
  background: #ffffff !important;
  border-radius: 12px !important;
}
.custom-dialog .el-dialog__header {
  background: #ffffff !important;
  border-radius: 12px 12px 0 0;
}
.custom-dialog .el-dialog__title {
  color: #1a1a1a !important;
  font-size: 16px !important;
  font-weight: 600 !important;
}
.custom-dialog .el-dialog__body {
  background: #ffffff !important;
  color: #303133 !important;
}
.custom-dialog .el-dialog__footer {
  background: #ffffff !important;
  border-radius: 0 0 12px 12px;
}
</style>
