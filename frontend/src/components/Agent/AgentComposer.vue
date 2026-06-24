<template>
  <div class="agent-composer">
    <div class="composer-surface">
      <div class="composer-toolbar">
        <div class="toolbar-left">
          <span class="toolbar-label">知识库</span>
          <el-select
            v-model="selectedKbValue"
            placeholder="选择知识库"
            class="kb-select"
            clearable
            @change="$emit('update:selectedKnowledgeBaseId', $event)"
          >
            <el-option
              v-for="item in knowledgeBaseOptions"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            />
          </el-select>
          <span v-if="selectedKnowledgeBaseName" class="tool-chip">{{ selectedKnowledgeBaseName }}</span>
        </div>
        <div class="toolbar-right">
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            :on-change="handleFileChange"
            class="upload-trigger"
          >
            <el-button plain>上传文件</el-button>
          </el-upload>
        </div>
      </div>

      <div class="composer-input">
        <el-input
          v-model="draft"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 3 }"
          resize="none"
          :placeholder="placeholder"
          @keydown.enter.exact.prevent="submit"
        />
      </div>

      <div v-if="selectedFileName" class="composer-meta">
        <span class="tool-chip subdued">{{ selectedFileName }}</span>
      </div>

      <div class="composer-actions">
        <span class="input-tip">Shift + Enter 换行，Enter 发送</span>
        <div class="action-buttons">
          <el-button
            v-if="canStop"
            plain
            class="stop-btn"
            @click="$emit('stop')"
          >
            停止生成
          </el-button>
          <el-button type="primary" class="send-btn" :loading="loading" @click="submit">
            开始研究
          </el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { UploadFile } from 'element-plus'

const props = defineProps<{
  modelValue: string
  loading?: boolean
  canStop?: boolean
  mode: '研究' | '分析' | '翻译'
  selectedKnowledgeBaseId?: number
  selectedKnowledgeBaseName?: string
  knowledgeBaseOptions: Array<{ id: number; name: string }>
  selectedFileName?: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string]
  'update:selectedKnowledgeBaseId': [value?: number]
  selectFile: [file: File]
  submit: [value: string]
  stop: []
}>()

const draft = computed({
  get: () => props.modelValue,
  set: (value: string) => emit('update:modelValue', value),
})

const selectedKbValue = computed({
  get: () => props.selectedKnowledgeBaseId,
  set: (value?: number) => emit('update:selectedKnowledgeBaseId', value),
})

const placeholder = computed(() => {
  return '直接输入问题，支持研究、分析、翻译、解读等任务'
})

const submit = () => emit('submit', draft.value)

const handleFileChange = (uploadFile: UploadFile) => {
  if (uploadFile.raw) {
    emit('selectFile', uploadFile.raw)
  }
}
</script>

<style scoped>
.agent-composer {
  padding: 0;
  background: transparent;
}

.composer-surface {
  width: 100%;
  border: 1px solid #d7e4f8;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.98);
  box-shadow: 0 10px 22px rgba(31, 41, 55, 0.045);
  padding: 8px 10px 7px;
}

.composer-toolbar,
.composer-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.toolbar-left,
.toolbar-right,
.composer-meta,
.action-buttons {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.toolbar-label {
  color: #5f7492;
  font-size: 13px;
  font-weight: 700;
}

.tool-chip {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 9px;
  border-radius: 999px;
  background: #eef5ff;
  color: #2563eb;
  font-size: 12px;
  font-weight: 700;
}

.tool-chip.subdued {
  background: #f6f8fb;
  color: #607085;
  font-weight: 500;
}

.kb-select {
  width: 200px;
}

.composer-input {
  margin: 6px 0 4px;
}

.composer-input :deep(.el-textarea__inner) {
  min-height: 48px !important;
  border-radius: 12px;
  border-color: #d7e2f1;
  box-shadow: none;
  line-height: 1.55;
  padding: 9px 11px;
}

.composer-meta {
  min-height: 24px;
  margin-bottom: 6px;
}

.send-btn,
.stop-btn {
  border-radius: 12px;
  padding: 0 14px;
}

.input-tip {
  color: #8090a7;
  font-size: 12px;
}

@media (max-width: 900px) {
  .composer-toolbar,
  .composer-actions {
    flex-direction: column;
    align-items: stretch;
  }

  .action-buttons {
    justify-content: flex-end;
  }

  .kb-select {
    width: 100%;
  }
}
</style>
