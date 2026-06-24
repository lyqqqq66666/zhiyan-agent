<template>
  <div class="side-panel glass-panel">
    <h3 class="panel-title">报告生成设置</h3>

    <div class="form-group">
      <label>数据集选择</label>
      <el-select
        v-model="localDataset"
        placeholder="请选择"
        class="w-full"
        @visible-change="handleSelectVisibleChange"
        @change="handleDatasetChange"
      >
        <el-option
          v-for="kb in knowledgeBases"
          :key="kb.knowledge_base_id"
          :label="kb.name"
          :value="kb.knowledge_base_id"
        />
      </el-select>
    </div>

    <div class="form-group">
      <label>研究目标</label>
      <el-input
        v-model="localGoal"
        type="textarea"
        :rows="3"
        placeholder="请输入分析指令，例如:分析一带一路倡议的舆情变化，重点关注东南亚国家的政策响应与媒体态度..."
        resize="none"
        class="input-textarea"
      />
      <div class="word-count">字数: {{ localGoal.length }}/500</div>
    </div>

    <div class="form-group evidence-group">
      <label>关联技术证据</label>
      <div class="search-box">
        <img src="@/assets/搜索.svg" class="search-icon" />
        <el-input v-model="localSearchQuery" />
      </div>
      <div class="evidence-list">
        <div v-for="item in localEvidenceList" :key="item.id" class="evidence-item">
          <el-checkbox v-model="item.checked" @change="handleEvidenceChange" />
          <div class="evidence-content">
            <div class="evidence-header">
              <div class="evidence-tags">
                <span
                  v-for="(type, index) in item.types"
                  :key="index"
                  class="evidence-tag"
                  :style="{ backgroundColor: item.bgColor, color: item.textColor }"
                >
                  {{ type }}
                </span>
              </div>
              <span class="evidence-date">{{ item.date }}</span>
            </div>
            <div class="evidence-name">{{ item.name }}</div>
          </div>
          <el-button class="view-btn" size="small" type="primary" plain @click="handleViewEvidence(item.content)">查看</el-button>
        </div>
      </div>

    </div>

    <div class="form-group model-group">
      <label>模型选择</label>
      <div class="search-box">
        <img src="@/assets/搜索.svg" class="search-icon" />
        <el-input v-model="localModelSearchQuery" />
      </div>
      <div class="model-list">
        <div v-for="model in filteredModelList" :key="model.id" class="model-item" @click="handleModelSelect(model)">
          <el-checkbox v-model="model.checked" />
          <div class="model-icon"></div>
          <div class="model-name">{{ model.id === 0 ? '默认模型' : model.model_name }}</div>
        </div>
      </div>
    </div>

    <el-button type="primary" class="generate-btn" @click="handleGenerate">开始生成报告</el-button>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'

interface EvidenceItem {
  id: number
  types: string[]
  name: string
  date: string
  content: string
  checked: boolean
  bgColor: string
  textColor: string
}
interface KnowledgeBase {
  knowledge_base_id: string
  name: string
}
interface Model {
  id: number
  model_name: string
  checked: boolean
}

const props = defineProps<{
  dataset: string
  goal: string
  searchQuery: string
  selectedModel: any
  evidenceList: EvidenceItem[]
  knowledgeBases: KnowledgeBase[]
  modelList: Model[]
}>()
const emit = defineEmits<{
  (event: 'update:dataset', value: string): void
  (event: 'update:goal', value: string): void
  (event: 'update:searchQuery', value: string): void
  (event: 'update:selectedModel', value: number): void
  (event: 'update:evidenceList', value: EvidenceItem[]): void
  (event: 'generate'): void
  (event: 'dataset-change', value: any): void
  (event: 'select-visible-change', value: boolean): void
  (event: 'view-evidence', content: string): void
}>()

// 监听evidenceList的变化，更新本地证据列表
const localEvidenceList = ref<EvidenceItem[]>([])
watch(() => props.evidenceList, (newList) => {
  localEvidenceList.value = [...newList]
}, { immediate: true, deep: true })

const localDataset = computed({
  get: () => props.dataset,
  set: (value) => emit('update:dataset', value)
})
const localGoal = computed({
  get: () => props.goal,
  set: (value) => emit('update:goal', value)
})
const localSearchQuery = computed({
  get: () => props.searchQuery,
  set: (value) => emit('update:searchQuery', value)
})
const localSelectedModel = computed({
  get: () => props.selectedModel,
  set: (value) => emit('update:selectedModel', value)
})

const localModelSearchQuery = ref('')

const filteredModelList = computed(() => {
  if (!localModelSearchQuery.value) {
    return props.modelList
  }
  const query = localModelSearchQuery.value.toLowerCase()
  return props.modelList.filter(model =>
    model.model_name.toLowerCase().includes(query)
  )
})

const handleGenerate = async () => {
  emit('generate')
}
const handleDatasetChange = (value: any) => {
  emit('dataset-change', value)
}
const handleSelectVisibleChange = (visible: boolean) => {
  emit('select-visible-change', visible)
}

const handleViewEvidence = (content: string) => {
  emit('view-evidence', content || '暂无内容')
}

const handleModelSelect = (selectedModel: Model) => {
  // 取消所有模型的选中状态
  props.modelList.forEach(model => {
    model.checked = false
  })
  // 只选中当前点击的模型
  selectedModel.checked = true
  // 更新选中的模型ID
  emit('update:selectedModel', selectedModel.id)
}

// 处理证据项复选框状态改变
const handleEvidenceChange = () => {
  // 更新父组件的evidenceList
  emit('update:evidenceList', [...localEvidenceList.value])
}
</script>

<style scoped>
/* 玻璃拟态公共类 */
.glass-panel {
  background: rgba(255, 255, 255, 0.1);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid rgba(255, 255, 255, 0.5);
  border-radius: 12px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.05);
}

/* 左侧边栏 */
.side-panel {
  width: 320px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  padding: 15px 24px;
}
.panel-title {
  font-size: 18px;
  font-weight: 600;
  margin-bottom: 8px;
  color: #1f2937;
}
.form-group {
  margin-bottom: 8px;
  padding-left: 1rem;
}
.form-group label {
  display: block;
  font-size: 14px;
  color: #4770e2;
  margin-bottom: 3px;
  font-weight: 500;
}
.w-full { width: 100%; }
.input-textarea :deep(.el-textarea__inner)::placeholder { font-size: 13px; }
.input-textarea :deep(.el-textarea__inner)::-webkit-input-placeholder { font-size: 13px; }
.input-textarea :deep(.el-textarea__inner)::-moz-placeholder { font-size: 13px; }
.input-textarea :deep(.el-textarea__inner)::-ms-input-placeholder { font-size: 13px; }
.input-textarea :deep(.el-textarea__inner) { scrollbar-width: none; /* Firefox */ }
.input-textarea :deep(.el-textarea__inner)::-webkit-scrollbar { display: none; /* Chrome, Safari, Edge */ }
.word-count {
  text-align: right;
  font-size: 10px;
  color: #9ca3af;
}

/* 证据列表 */
.evidence-group {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.search-box {
  position: relative;
  display: flex;
  align-items: center;
}
.search-icon {
  position: absolute;
  left: 8px;
  width: 20px;
  height: 20px;
  z-index: 1;
}
.search-box :deep(.el-input__wrapper) {
  padding-left: 36px;
}
.evidence-list {
  margin-top: 2px;
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 120px;
  min-height: 120px;
  scrollbar-width: none;
}
.evidence-list::-webkit-scrollbar {
  display: none; /* Chrome, Safari, Edge */
}
.evidence-item {
  display: flex;
  align-items: center;
  background: #fff;
  padding: 4px 8px;
  border-radius: 8px;
  gap: 12px;
  border: 1px solid transparent;
  transition: all 0.2s;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}
.evidence-item:hover { border-color: #bfdbfe; }
.evidence-content { flex: 1; overflow: hidden; }
.evidence-header { display: flex; justify-content: space-between; margin-bottom: 1px; align-items: center; }
.evidence-tags { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }
.evidence-tag {
  font-size: 10px;
  padding: 0 6px;
  border-radius: 999px;
  font-weight: 500;
  white-space: nowrap;
}
.evidence-date { font-size: 10px; color: #9ca3af; }
.evidence-name {
  font-size: 10px;
  color: #b7b7b7;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.view-btn { padding: 4px 8px; font-size: 12px; }
.generate-btn {
  margin: auto;
  width: 80%;
  height: 40px;
  font-size: 15px;
  border-radius: 15px;
}

/* 模型列表 */
.model-group {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.model-list {
  margin-top: 2px;
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 120px;
  min-height: 120px;
  scrollbar-width: none;
}
.model-list::-webkit-scrollbar {
  display: none; /* Chrome, Safari, Edge */
}
.model-item {
  display: flex;
  align-items: center;
  background: #fff;
  padding: 3px 8px;
  border-radius: 8px;
  gap: 12px;
  border: 1px solid transparent;
  transition: all 0.2s;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}
.model-item:hover { border-color: #bfdbfe; }
.model-item :deep(.el-checkbox) {
  display: flex;
  align-items: center;
}

.model-icon {
  width: 28px;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 9999px;
  border: 1px solid #ccc;
}
.model-icon img {
  width: 100%;
  height: 100%;
}
.model-name {
  font-size: 15px;
  color: #333;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
