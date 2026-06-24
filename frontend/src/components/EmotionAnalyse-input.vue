<template>
  <el-tabs v-model="activeName" class="demo-tabs" @tab-click="handleClick">
    <el-tab-pane label="文本输入" name="first">
      <el-input
        v-model="textarea"
        style="width: 95%"
        :rows="20"
        type="textarea"
        placeholder="在此粘贴需要分析的文本内容"
      />
    </el-tab-pane>
    <el-tab-pane label="文件上传" name="second">
      <el-upload
        class="upload-demo"
        action=""
        :limit="1"
        :on-success="handleSuccess"
        :on-error="handleError"
      >
        <el-button type="primary">点击上传文件</el-button>
        <template #tip>
          <div class="el-upload__tip">支持 txt、csv、json 等格式文件</div>
        </template>
      </el-upload>
    </el-tab-pane>
  </el-tabs>
</template>

<script lang="ts" setup>
import { ref, watchEffect } from 'vue'
import emitter from '@/utils/emitter'
import type { TabsPaneContext } from 'element-plus'
const textarea = ref('')
const activeName = ref('first')

const handleClick = (tab: TabsPaneContext, event: Event) => {
  console.log(tab, event)
}
const handleSuccess = (response: any, file: any, fileList: any) => {
  console.log('上传成功:', response, file, fileList)
}
const handleError = (err: any, file: any, fileList: any) => {
  console.log('上传失败:', err, file, fileList)
}

watchEffect(() => {
  emitter.emit('text-updated', textarea.value)
})
</script>

<style scoped>
.demo-tabs > .el-tabs__content {
  padding: 32px;
  color: #6b778c;
  font-size: 32px;
  font-weight: 600;
}
.demo-tabs {
  width: 100%;
}
/* 让 scoped 样式能影响 Element Plus 内部元素 */
:deep(.el-tabs__item) {
  font-size: 18px; /* 你想要的字体大小 */
  font-weight: 600; /* 可选，让字体更醒目 */
}
</style>
