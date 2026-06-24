<template>
  <div class="kb-sidebar">
    <div class="search-bar">
      <el-input
        v-model="searchKeyword"
        placeholder="搜索知识库"
        class="search-input"
        :prefix-icon="Search"
      />
      <el-button class="new-btn" @click="handleCreate">
        <el-icon><Plus /></el-icon>
        新建知识库
      </el-button>
    </div>

    <div class="kb-list">
      <div
        v-for="kb in filteredKbList"
        :key="kb.id"
        class="kb-card"
        :class="{ active: selectedId === kb.id }"
        @click="handleSelect(kb.id)"
      >
        <div class="kb-icon">
          <el-icon :size="24" color="#409eff"><Folder /></el-icon>
        </div>
        <div class="kb-info">
          <div class="kb-name" @click.stop>
            <el-input
              v-if="editingKbId === kb.id"
              v-model="editingKbName"
              size="small"
              ref="renameInput"
              @blur="confirmRename(kb)"
              @keyup.enter="confirmRename(kb)"
              @click.stop
            />
            <span v-else>{{ kb.name }}</span>
          </div>
          <div class="kb-meta">
            <span class="count">数量: {{ kb.count }}</span>
            <!-- Date can be added if available in API, otherwise mock or omit -->
            <!-- <span class="date">最近更新: 2026.1.13</span> -->
          </div>
        </div>
        <div class="kb-actions" @click.stop>
          <el-dropdown trigger="click" @command="(cmd: string) => handleCommand(cmd, kb)">
            <el-icon><MoreFilled /></el-icon>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="rename">重命名</el-dropdown-item>
                <el-dropdown-item command="delete" style="color: #f56c6c">删除</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>
    </div>

    <!-- Reusing the Modal for creation -->
    <AddToKnowledgeBaseModal v-model:visible="createModalVisible" :news-id="null" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { Search, Plus, Folder, MoreFilled } from '@element-plus/icons-vue'
import { useKnowledgeBaseStore } from '@/stores/knowledgeBase'
import { storeToRefs } from 'pinia'
import AddToKnowledgeBaseModal from '@/components/AddToKnowledgeBaseModal.vue'

const props = defineProps<{
  modelValue: number | undefined
}>()

const emit = defineEmits(['update:modelValue'])

const store = useKnowledgeBaseStore()
const { knowledgeBases } = storeToRefs(store)

const searchKeyword = ref('')
const createModalVisible = ref(false)

const filteredKbList = computed(() => {
  if (!searchKeyword.value) return knowledgeBases.value
  return knowledgeBases.value.filter((kb) =>
    kb.name.toLowerCase().includes(searchKeyword.value.toLowerCase()),
  )
})

const selectedId = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val),
})

const handleSelect = (id: number) => {
  selectedId.value = id
}

const handleCreate = () => {
  createModalVisible.value = true
}

import { ElMessageBox, ElMessage } from 'element-plus'
import type { KnowledgeBase } from '@/stores/knowledgeBase'

const editingKbId = ref<number | undefined>(undefined)
const editingKbName = ref('')
const renameInput = ref()

const handleCommand = (command: string, kb: KnowledgeBase) => {
  if (command === 'rename') {
    startRename(kb)
  } else if (command === 'delete') {
    handleDelete(kb)
  }
}

const startRename = (kb: KnowledgeBase) => {
  editingKbId.value = kb.id
  editingKbName.value = kb.name
  // Focus input on next tick
  setTimeout(() => {
    if (renameInput.value && Array.isArray(renameInput.value)) {
      renameInput.value[0]?.focus()
    } else if (renameInput.value) {
      renameInput.value.focus()
    }
  }, 100)
}

const confirmRename = async (kb: KnowledgeBase) => {
  if (editingKbId.value !== kb.id) return

  if (!editingKbName.value || !editingKbName.value.trim()) {
    ElMessage.warning('名称不能为空')
    editingKbId.value = undefined
    return
  }

  // If name hasn't changed, just cancel
  if (editingKbName.value === kb.name) {
    editingKbId.value = undefined
    return
  }

  try {
    await store.renameKnowledgeBase(kb.id, editingKbName.value.trim())
    ElMessage.success('重命名成功')
  } catch (e) {
    ElMessage.error('重命名失败')
  } finally {
    editingKbId.value = undefined
  }
}

const handleDelete = async (kb: KnowledgeBase) => {
  if (confirm(`确定要删除知识库 "${kb.name}" 吗?`)) {
    try {
      await store.deleteKnowledgeBase(kb.id)
      ElMessage.success('删除成功')
      // If deleted currently selected KB, select another one
      if (selectedId.value === kb.id) {
        selectedId.value = undefined
      }
    } catch (e) {
      ElMessage.error('删除失败')
    }
  }
}

onMounted(() => {
  store.fetchKnowledgeBases()
})

// Auto-select first if none selected
watch(
  filteredKbList,
  (list) => {
    if (list.length > 0 && !selectedId.value) {
      selectedId.value = list[0].id
    }
  },
  { immediate: true },
)
</script>

<style scoped>
.kb-sidebar {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 10px;
}

.search-bar {
  display: flex;
  gap: 10px;
  margin-bottom: 20px;
}

.search-input {
  flex: 1;
}

.new-btn {
  padding: 8px;
}

.kb-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 15px;
  width: 100%; /* Ensure full width */
}

.kb-card {
  display: flex;
  align-items: center;
  padding: 15px;
  border-radius: 8px;
  background-color: #fff;
  border: 1px solid #ebeef5;
  cursor: pointer;
  transition: all 0.3s;
  width: 100%; /* Explicitly force full width */
  box-sizing: border-box;
}

.kb-card:hover {
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
}

.kb-card.active {
  background-color: #ecf5ff;
  border-color: #409eff;
}

.kb-icon {
  margin-right: 15px;
  display: flex;
  align-items: center;
}

.kb-info {
  flex: 1;
}

.kb-name {
  font-weight: bold;
  color: #303133;
  margin-bottom: 5px;
}

.kb-meta {
  font-size: 12px;
  color: #909399;
  display: flex;
  justify-content: space-between;
}
.kb-actions {
  color: #909399;
}
</style>
