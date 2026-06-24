<template>
  <el-dialog v-model="visible" title="提示" width="30%" :before-close="handleClose" center>
    <div class="content">
      <p>需要登录才可以使用{{ featureName }}功能</p>
    </div>
    <template #footer>
      <span class="dialog-footer">
        <el-button type="primary" @click="goToLogin"> 去登录 </el-button>
      </span>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

const props = defineProps<{
  visible: boolean
  featureName: string
}>()

const emit = defineEmits(['update:visible'])

const router = useRouter()

const visible = computed({
  get: () => props.visible,
  set: (val) => emit('update:visible', val),
})

const handleClose = () => {
  visible.value = false
}

const goToLogin = () => {
  visible.value = false
  router.push('/Login')
}
</script>

<style scoped>
.content {
  text-align: center;
  font-size: 16px;
  padding: 20px 0;
}
.dialog-footer {
  display: flex;
  justify-content: center;
}
</style>
