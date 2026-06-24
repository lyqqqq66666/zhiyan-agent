<template>
  <el-dialog
    v-model="dialogVisible"
    :title="dialogTitle"
    width="400px"
    :close-on-click-modal="false"
    align-center
    class="custom-dialog"
  >
    <div class="kb-list" v-if="!isPureCreateMode">
      <el-radio-group v-model="selectedKbId" class="kb-radio-group">
        <div v-for="kb in knowledgeBases" :key="kb.id" class="kb-item">
          <el-radio :label="kb.id" :value="kb.id" class="kb-radio">
            <span class="kb-name">{{ kb.name }}</span>
          </el-radio>
          <span class="kb-count">{{ kb.count }}</span>
        </div>
      </el-radio-group>
    </div>

    <div class="new-kb-input">
      <el-input v-model="newKbName" placeholder="在这里输入新建知识库的名称" :class="{'input-with-btn': !isPureCreateMode}">
        <template #append v-if="!isPureCreateMode">
          <el-button type="primary" class="new-btn" @click="handleCreateKb">新建</el-button>
        </template>
      </el-input>
    </div>

    <template #footer>
      <span class="dialog-footer">
        <el-button type="primary" class="confirm-btn" @click="handleConfirm">确定</el-button>
      </span>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useKnowledgeBaseStore } from '@/stores/knowledgeBase'
import { storeToRefs } from 'pinia'
import { ElMessage } from 'element-plus'

const props = defineProps<{
  visible: boolean
  newsId: number | string | null
}>()

const emit = defineEmits<{
  (e: 'update:visible', value: boolean): void
  (e: 'confirm'): void
}>()

const store = useKnowledgeBaseStore()
const { knowledgeBases } = storeToRefs(store)

const dialogVisible = computed({
  get: () => props.visible,
  set: (val) => emit('update:visible', val),
})

const isPureCreateMode = computed(() => props.newsId === null)
const dialogTitle = computed(() => isPureCreateMode.value ? '新建知识库' : '添加到知识库')

const selectedKbId = ref<number | string | undefined>(undefined)
const newKbName = ref('')

// Set default selection when dialog opens
watch(
  () => props.visible,
  async (val) => {
    if (val) {
      await store.fetchKnowledgeBases()
      if (knowledgeBases.value.length > 0 && selectedKbId.value === undefined) {
        selectedKbId.value = knowledgeBases.value[0].id
      }
    }
    if (!val) {
      newKbName.value = ''
    }
  },
)

const handleCreateKb = async () => {
  if (!newKbName.value.trim()) {
    ElMessage.warning('请输入知识库名称')
    return
  }

  await store.addKnowledgeBase(newKbName.value)
  ElMessage.success('知识库创建成功')
  // Automatically select the new KB (assuming it's the last one added after refresh)
  if (knowledgeBases.value.length > 0) {
    const newKb = knowledgeBases.value[knowledgeBases.value.length - 1]
    selectedKbId.value = newKb.id
  }
  newKbName.value = ''
}

const handleConfirm = async () => {
  if (isPureCreateMode.value) {
    if (!newKbName.value.trim()) {
      ElMessage.warning('请输入知识库名称')
      return
    }
    await store.addKnowledgeBase(newKbName.value)
    ElMessage.success('知识库创建成功')
    dialogVisible.value = false
    emit('confirm')
    newKbName.value = ''
    return
  }

  if (selectedKbId.value === undefined) {
    ElMessage.warning('请选择一个知识库')
    return
  }
  if (props.newsId !== null) {
    store.addToKnowledgeBase(selectedKbId.value as number, props.newsId)
    ElMessage.success('添加成功')
    dialogVisible.value = false
    emit('confirm')
  }
}
</script>

<style scoped>
.kb-list {
  margin-bottom: 20px;
}

.kb-radio-group {
  display: flex;
  flex-direction: column;
  width: 100%;
}

.kb-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  padding: 8px 0;
}

.kb-radio {
  margin-right: 0;
  height: auto;
}

.kb-name {
  font-size: 16px;
  color: #333;
  margin-left: 8px;
}

.kb-count {
  color: #999;
  font-size: 14px;
}

.new-kb-input {
  margin-top: 20px;
  margin-bottom: 20px;
}

.input-with-btn :deep(.el-input-group__append) {
  background-color: #409eff;
  border-color: #409eff;
  color: white;
  padding: 0;
}

.new-btn {
  width: 80px;
  height: 100%;
  border-radius: 0;
  color: white;
  font-weight: normal;
}
.new-btn:hover {
  background-color: #66b1ff;
  border-color: #66b1ff;
  color: white;
}

.dialog-footer {
  display: flex;
  justify-content: center;
  padding-bottom: 10px;
}

.confirm-btn {
  width: 200px;
  height: 40px;
  font-size: 16px;
  border-radius: 20px;
}

:deep(.el-dialog__header) {
  text-align: center;
  margin-right: 0;
  padding-bottom: 20px;
}

:deep(.el-dialog__title) {
  font-size: 20px;
  font-weight: 500;
}

:deep(.el-dialog__body) {
  padding-top: 10px;
  padding-bottom: 10px;
}
</style>
