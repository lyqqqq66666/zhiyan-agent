<template>
  <el-dialog
    v-model="dialogVisible"
    title="上传本地文件"
    width="600px"
    :close-on-click-modal="false"
    align-center
    class="upload-dialog"
  >
    <div class="upload-container">
      <el-upload
        class="upload-area"
        drag
        action="#"
        :auto-upload="false"
        :on-change="handleFileChange"
        :on-remove="handleRemove"
        :show-file-list="false"
        multiple
      >
        <el-icon class="el-icon--upload"><upload-filled /></el-icon>
        <div class="el-upload__text">拖拽本地文件到处上传</div>
        <div class="el-upload__tip">支持: pdf、word、txt等格式文件，单个文件不超过100MB</div>
      </el-upload>

      <!-- Custom File List Grid -->
      <div class="file-list-grid" v-if="fileList.length > 0">
        <div v-for="file in fileList" :key="file.uid" class="file-item">
          <div class="file-icon">
            <el-icon v-if="getFileType(file.name) === 'pdf'" color="#F56C6C"><Document /></el-icon>
            <el-icon v-else-if="getFileType(file.name) === 'word'" color="#409EFF"
              ><Document
            /></el-icon>
            <el-icon v-else color="#909399"><Document /></el-icon>
            <!-- Note: Ideally use SVG assets if available, here using generic icons with color -->
          </div>
          <div class="file-info">
            <div class="file-name" :title="file.name">{{ file.name }}</div>
            <div class="file-size">{{ formatSize(file.size || 0) }}</div>
          </div>
          <div class="file-remove" @click.stop="handleRemove(file)">
            <el-icon><CircleClose /></el-icon>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <span class="dialog-footer">
        <el-button type="primary" class="confirm-btn" @click="handleConfirm" :loading="uploading">
          确定
        </el-button>
      </span>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { UploadFilled, Document, CircleClose } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import type { UploadFile, UploadUserFile } from 'element-plus'
import { uploadFileToKnowledgeBase } from '@/api/collection'

const props = defineProps<{
  visible: boolean
  kbId: number | undefined
}>()

const emit = defineEmits<{
  (e: 'update:visible', value: boolean): void
  (e: 'success'): void
}>()

const dialogVisible = computed({
  get: () => props.visible,
  set: (val) => emit('update:visible', val),
})

const fileList = ref<UploadUserFile[]>([])
const uploading = ref(false)

const handleFileChange = (uploadFile: UploadFile) => {
  // Add to our list logic
  fileList.value.push(uploadFile)
}

const handleRemove = (file: UploadFile | UploadUserFile) => {
  const index = fileList.value.indexOf(file)
  if (index !== -1) {
    fileList.value.splice(index, 1)
  }
}

const getFileType = (name: string) => {
  if (name.endsWith('.pdf')) return 'pdf'
  if (name.endsWith('.doc') || name.endsWith('.docx')) return 'word'
  if (name.endsWith('.txt')) return 'txt'
  return 'other'
}

const formatSize = (bytes: number) => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(0)) + '' + sizes[i]
}

const handleConfirm = async () => {
  if (!fileList.value.length) {
    ElMessage.warning('请先选择文件')
    return
  }
  if (!props.kbId) {
    ElMessage.error('未选择知识库')
    return
  }

  uploading.value = true
  try {
    for (const file of fileList.value) {
      if (file.raw) {
        await uploadFileToKnowledgeBase(file.raw, props.kbId)
      }
    }
    ElMessage.success('上传成功')
    fileList.value = []
    dialogVisible.value = false
    emit('success')
  } catch (error) {
    console.error(error)
    ElMessage.error('上传失败')
  } finally {
    uploading.value = false
  }
}
</script>

<style scoped>
.upload-dialog :deep(.el-dialog__body) {
  padding: 20px 40px;
}

.upload-area :deep(.el-upload-dragger) {
  width: 100%;
  height: 200px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  border: 1px dashed #d9d9d9;
  border-radius: 6px;
  transition: border-color 0.3s;
}

.upload-area :deep(.el-upload-dragger:hover) {
  border-color: #409eff;
}

.el-icon--upload {
  font-size: 48px;
  color: #409eff;
  margin-bottom: 10px;
}

.el-upload__text {
  font-size: 16px;
  color: #409eff;
  margin-bottom: 5px;
}

.el-upload__tip {
  font-size: 12px;
  color: #909399;
}

.file-list-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 15px;
  margin-top: 20px;
}

.file-item {
  border: 1px solid #ebeef5;
  border-radius: 4px;
  padding: 10px;
  display: flex;
  align-items: center;
  position: relative;
}

.file-icon {
  font-size: 24px;
  margin-right: 10px;
  display: flex;
  align-items: center;
}

.file-info {
  flex: 1;
  overflow: hidden;
}

.file-name {
  font-size: 14px;
  color: #333;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-size {
  font-size: 12px;
  color: #999;
}

.file-remove {
  cursor: pointer;
  color: #999;
  position: absolute;
  top: 5px;
  right: 5px;
}
.file-remove:hover {
  color: #f56c6c;
}

.dialog-footer {
  display: flex;
  justify-content: center;
  padding-bottom: 20px;
}
.confirm-btn {
  width: 150px;
  border-radius: 20px;
}
</style>
