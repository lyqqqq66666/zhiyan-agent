<template>
  <el-dialog
    :model-value="modelValue"
    :title="confirmation?.title || '确认操作'"
    width="420px"
    align-center
    class="agent-confirm-dialog"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <p class="confirm-desc">
      {{ confirmation?.description || '知砚 Agent 将执行该操作，请确认是否继续。' }}
    </p>
    <div v-if="kbOptions.length" class="kb-select-wrap">
      <span class="kb-label">选择知识库</span>
      <el-select v-model="selectedKbId" placeholder="请选择一个知识库" class="kb-select">
        <el-option
          v-for="kb in kbOptions"
          :key="kb.id"
          :label="`${kb.name}${kb.count !== undefined ? `（${kb.count}）` : ''}`"
          :value="kb.id"
        />
      </el-select>
    </div>
    <template #footer>
      <el-button @click="handleCancel">取消</el-button>
      <el-button type="primary" @click="handleConfirm">确认执行</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import type { AgentConfirmation } from '@/api/agent'

const props = defineProps<{
  modelValue: boolean
  confirmation?: AgentConfirmation
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  confirm: [approved: boolean, extraPayload?: Record<string, any>]
}>()

const selectedKbId = ref<number>()

const kbOptions = computed(() => {
  const options = props.confirmation?.payload?.knowledge_base_options
  return Array.isArray(options) ? options : []
})

watch(
  () => props.confirmation,
  (confirmation) => {
    selectedKbId.value = confirmation?.payload?.knowledge_base_id
      || kbOptions.value[0]?.id
  },
  { immediate: true },
)

const handleCancel = () => {
  emit('confirm', false)
  emit('update:modelValue', false)
}

const handleConfirm = () => {
  if (kbOptions.value.length && !selectedKbId.value) {
    ElMessage.warning('请选择一个知识库')
    return
  }
  emit('confirm', true, selectedKbId.value ? { knowledge_base_id: selectedKbId.value } : undefined)
  emit('update:modelValue', false)
}
</script>

<style scoped>
.confirm-desc {
  margin: 0;
  color: #303133;
  font-size: 14px;
  line-height: 1.7;
}

.kb-select-wrap {
  margin-top: 16px;
}

.kb-label {
  display: block;
  margin-bottom: 8px;
  color: #526070;
  font-size: 13px;
}

.kb-select {
  width: 100%;
}
</style>
