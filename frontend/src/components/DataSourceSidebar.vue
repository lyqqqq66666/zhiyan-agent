<template>
  <div class="data-source-container">
    <!-- 选择主题 -->
    <div class="topic-section">
      <h3 class="section-title">选择主题</h3>
      <div class="topic-checkboxes">
        <el-checkbox v-model="topics.military" label="军事" />
        <el-checkbox v-model="topics.politics" label="政治" />
        <el-checkbox v-model="topics.economy" label="经济" />
        <el-checkbox v-model="topics.livelihood" label="民生" />
        <el-checkbox v-model="topics.theme1" label="主题1" />
        <el-checkbox v-model="topics.theme2" label="主题2" />
        <el-checkbox v-model="topics.theme3" label="主题3" />
        <el-checkbox v-model="topics.theme4" label="主题4" />
      </div>
    </div>

    <!-- 当前数据源 -->
    <div class="data-source-section">
      <h3 class="section-title">当前数据源</h3>

      <!-- 添加数据源按钮 -->
      <el-button class="add-source-btn" @click="showAddDialog = true">
        <el-icon class="add-icon"><Plus /></el-icon>
        添加数据源
      </el-button>

      <!-- 数据源列表 -->
      <div class="source-list">
        <div v-for="(source, index) in dataSources" :key="index" class="source-item">
          <span class="source-url">{{ source }}</span>
          <el-icon class="remove-icon" @click="removeSource(index)">
            <Close />
          </el-icon>
        </div>
      </div>
    </div>

    <!-- 底部按钮 -->
    <div class="action-buttons">
      <el-button type="primary" @click="submitForm">提交</el-button>
      <el-button @click="resetForm">取消</el-button>
    </div>

    <!-- 添加数据源对话框 -->
    <el-dialog v-model="showAddDialog" title="添加数据源" width="500px">
      <el-input
        v-model="newSourceUrl"
        placeholder="请输入网址 URL（例如：https://www.bbc.com/news/articles）"
        clearable
      />
      <template #footer>
        <el-button @click="showAddDialog = false">取消</el-button>
        <el-button type="primary" @click="addSource">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { Plus, Close } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

// 主题选择状态
const topics = reactive({
  military: true,
  politics: false,
  economy: true,
  livelihood: false,
  theme1: false,
  theme2: false,
  theme3: false,
  theme4: false,
})

// 数据源列表（模拟数据）
const dataSources = ref<string[]>([
  'https://www.bbc.com/news/articles',
  'https://www.youtube.com/watch?v=',
  'https://cn.nytimes.com/business/20',
  'https://cn.nytimes.com/business/20',
  'https://cn.nytimes.com/business/20',
])

// 添加数据源对话框
const showAddDialog = ref(false)
const newSourceUrl = ref('')

// 添加数据源
const addSource = () => {
  if (!newSourceUrl.value.trim()) {
    ElMessage.warning('请输入有效的 URL')
    return
  }

  // 简单的 URL 验证
  try {
    new URL(newSourceUrl.value)
    dataSources.value.push(newSourceUrl.value)
    newSourceUrl.value = ''
    showAddDialog.value = false
    ElMessage.success('数据源已添加')
  } catch (error) {
    ElMessage.error('请输入有效的 URL 格式')
  }
}

// 删除数据源
const removeSource = (index: number) => {
  dataSources.value.splice(index, 1)
  ElMessage.success('数据源已删除')
}

// 提交表单
const submitForm = () => {
  const selectedTopics = Object.entries(topics)
    .filter(([_, value]) => value)
    .map(([key]) => key)

  console.log('选中的主题:', selectedTopics)
  console.log('数据源列表:', dataSources.value)

  // TODO: 调用后端接口保存数据
  ElMessage.success('数据已提交（接口待开发）')
}

// 重置表单
const resetForm = () => {
  // 重置主题选择
  Object.keys(topics).forEach((key) => {
    topics[key as keyof typeof topics] = false
  })

  // 清空数据源
  dataSources.value = []

  ElMessage.info('已重置')
}
</script>

<style scoped>
.data-source-container {
  width: 100%;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 24px;
  height: 100%;
  box-sizing: border-box;
}

/* 主题选择部分 */
.topic-section {
  width: 100%;
}

.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #409eff;
  margin-bottom: 12px;
  padding-left: 8px;
}

.topic-checkboxes {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  padding: 12px;
  background: #f5f7fa;
  border-radius: 6px;
}

.topic-checkboxes :deep(.el-checkbox) {
  margin-right: 0;
}

/* 数据源部分 */
.data-source-section {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.add-source-btn {
  width: 100%;
  margin-bottom: 16px;
  border: 1px dashed #409eff;
  color: #409eff;
  background: #ecf5ff;
}

.add-source-btn:hover {
  background: #d9ecff;
  border-color: #66b1ff;
}

.add-icon {
  margin-right: 6px;
}

/* 数据源列表 */
.source-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-height: 0;
  padding: 4px;
}

.source-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  background: #f5f7fa;
  border-radius: 4px;
  border: 1px solid #e4e7ed;
  transition: all 0.2s;
}

.source-item:hover {
  background: #ecf5ff;
  border-color: #409eff;
}

.source-url {
  flex: 1;
  font-size: 13px;
  color: #606266;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin-right: 8px;
}

.remove-icon {
  font-size: 16px;
  color: #909399;
  cursor: pointer;
  flex-shrink: 0;
  transition: color 0.2s;
}

.remove-icon:hover {
  color: #f56c6c;
}

/* 底部按钮 */
.action-buttons {
  display: flex;
  gap: 12px;
  padding-top: 16px;
  border-top: 1px solid #e4e7ed;
}

.action-buttons .el-button {
  flex: 1;
}

/* 滚动条样式 */
.source-list::-webkit-scrollbar {
  width: 6px;
}

.source-list::-webkit-scrollbar-track {
  background: #f1f1f1;
  border-radius: 3px;
}

.source-list::-webkit-scrollbar-thumb {
  background: #c1c1c1;
  border-radius: 3px;
}

.source-list::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}
</style>
