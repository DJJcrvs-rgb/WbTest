<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch, Teleport } from 'vue'
import type { FormInstance } from '@arco-design/web-vue'
import type { ApiModule } from '../../services/interfaceService'
import { IconClose } from '@arco-design/web-vue/es/icon'
import { useThemeStore } from '@/store/themeStore'

interface Props {
  visible: boolean
  type: 'create' | 'edit'
  loading: boolean
  apis?: ApiModule[]
  currentModule?: ApiModule
  parentId?: number
}

const props = withDefaults(defineProps<Props>(), {
  loading: false
})

const emit = defineEmits<{
  (e: 'update:visible', visible: boolean): void
  (e: 'submit', formData: any): void
}>()

const themeStore = useThemeStore()
const formRef = ref<FormInstance>()
const isDarkTheme = computed(() => themeStore.isBlack)

// 表单数据
const formData = ref({
  name: '',
  description: '',
  parent: undefined as number | undefined
})

// 表单验证规则
const rules = {
  name: [
    { required: true, message: '请输入模块名称' }
  ]
}

const unlockBodyScroll = () => {
  document.body.style.overflow = ''
}

// 关闭弹窗
const handleClose = () => {
  emit('update:visible', false)
  resetForm()
}

const handleKeydown = (event: KeyboardEvent) => {
  if (props.visible && event.key === 'Escape' && !props.loading) {
    handleClose()
  }
}

// 重置表单
const resetForm = () => {
  formData.value = {
    name: '',
    description: '',
    parent: undefined
  }
}

// 提交表单
const handleSubmit = async () => {
  if (!formRef.value) return
  
  try {
    await formRef.value.validate()
    emit('submit', {
      ...formData.value,
      parent: formData.value.parent || props.parentId || undefined
    })
  } catch (error) {
    // 表单验证失败
    console.error('表单验证失败:', error)
  }
}

// 监听visible变化,初始化表单数据
watch(() => props.visible, (newVal) => {
  document.body.style.overflow = newVal ? 'hidden' : ''
  if (newVal && props.type === 'edit' && props.currentModule) {
    formData.value = {
      name: props.currentModule.name,
      description: props.currentModule.description || '',
      parent: props.currentModule.parent === null ? undefined : props.currentModule.parent
    }
  } else {
    resetForm()
  }
}, { immediate: true })

watch(() => props.visible, (newVal) => {
  if (newVal) {
    window.addEventListener('keydown', handleKeydown)
  } else {
    window.removeEventListener('keydown', handleKeydown)
  }
}, { immediate: true })

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
  unlockBodyScroll()
})
</script>

<template>
  <Teleport to="body">
    <div v-if="visible" class="module-form-overlay" :class="isDarkTheme ? 'module-form-overlay--dark' : 'module-form-overlay--light'">
      <div class="module-form-backdrop" @click="handleClose"></div>
      <a-card
        :bordered="false"
        class="module-form-card"
      >
        <template #title>
          <div class="module-form-header">
            <span>{{ type === 'create' ? '新建模块' : '编辑模块' }}</span>
            <a-button type="text" class="module-form-close" :disabled="loading" @click="handleClose">
              <template #icon>
                <icon-close />
              </template>
            </a-button>
          </div>
        </template>
        <a-form
          ref="formRef"
          :model="formData"
          :rules="rules"
          layout="vertical"
          autocomplete="off"
        >
          <a-form-item field="name" label="模块名称" validate-trigger="blur">
            <a-input
              v-model="formData.name"
              placeholder="请输入模块名称"
              allow-clear
              :disabled="loading"
              aria-label="模块名称输入框"
              autocomplete="off"
            />
          </a-form-item>
          <a-form-item v-if="type === 'create'" field="parent" label="父级模块" validate-trigger="blur">
            <a-select
              v-model="formData.parent"
              placeholder="请选择父级模块（可选）"
              allow-clear
              :disabled="loading || !!parentId"
            >
              <a-option
                v-for="api in apis"
                :key="api.id"
                :value="api.id"
              >
                {{ api.name }}
              </a-option>
            </a-select>
          </a-form-item>
          <a-form-item field="description" label="模块描述" validate-trigger="blur">
            <a-textarea
              v-model="formData.description"
              placeholder="请输入模块描述"
              allow-clear
              :disabled="loading"
            />
          </a-form-item>
          <div class="module-form-footer">
            <a-button class="module-form-cancel" :disabled="loading" aria-label="取消" @click="handleClose">取消</a-button>
            <a-button type="primary" :loading="loading" @click="handleSubmit" aria-label="确定">确定</a-button>
          </div>
        </a-form>
      </a-card>
    </div>
  </Teleport>
</template>

<style scoped>
.module-form-overlay {
  position: fixed;
  inset: 0;
  z-index: 3000;
  display: flex;
  align-items: center;
  justify-content: center;
}

.module-form-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(15, 23, 42, 0.48);
  backdrop-filter: blur(2px);
}

.module-form-overlay--light .module-form-backdrop {
  background: rgba(15, 23, 42, 0.34);
}

.module-form-overlay--dark .module-form-backdrop {
  background: rgba(2, 6, 23, 0.68);
}

.module-form-card {
  position: relative;
  z-index: 1;
  width: 500px;
  max-width: calc(100vw - 32px);
  border-radius: 10px !important;
  box-shadow: 0 24px 64px rgba(2, 6, 23, 0.32) !important;
}

.module-form-overlay--light .module-form-card {
  background: #ffffff !important;
  border: 1px solid #e2e8f0 !important;
}

.module-form-overlay--dark .module-form-card {
  background: rgb(30, 41, 59) !important;
  border: 1px solid rgb(71, 85, 105) !important;
}

.module-form-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: 600;
}

.module-form-overlay--light .module-form-header {
  color: rgb(15, 23, 42);
}

.module-form-overlay--dark .module-form-header {
  color: rgb(241, 245, 249);
}

.module-form-close {
  margin-left: auto;
}

.module-form-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 24px;
}

.module-form-cancel {
  width: 96px;
}

.module-form-footer :deep(.arco-btn-primary) {
  width: 96px;
}

.module-form-card :deep(.arco-card-header) {
  height: auto;
  padding: 18px 20px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.2);
}

.module-form-card :deep(.arco-card-body) {
  padding: 20px;
}

.module-form-overlay--light .module-form-card :deep(.arco-form-item-label) {
  color: rgb(51, 65, 85);
}

.module-form-overlay--dark .module-form-card :deep(.arco-form-item-label) {
  color: rgb(203, 213, 225);
}

.module-form-overlay--dark .module-form-card :deep(.arco-input-wrapper),
.module-form-overlay--dark .module-form-card :deep(.arco-select-view),
.module-form-overlay--dark .module-form-card :deep(.arco-textarea-wrapper) {
  background-color: rgb(15, 23, 42) !important;
  border-color: rgb(71, 85, 105) !important;
}

.module-form-overlay--dark .module-form-card :deep(.arco-input-wrapper input),
.module-form-overlay--dark .module-form-card :deep(.arco-select-view-value),
.module-form-overlay--dark .module-form-card :deep(.arco-textarea) {
  color: rgb(226, 232, 240) !important;
}
</style>
