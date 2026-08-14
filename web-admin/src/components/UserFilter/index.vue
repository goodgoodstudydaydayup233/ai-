<!--
所属用户筛选下拉（仅超级管理员可见）
@功能
  - 数据源：系统用户列表（GET /user，需系统用户查看权限，超管具备）
  - 仅超级管理员渲染该筛选项；普通用户不展示、不加载
  - 选中值即用户 ID（字符串），通过 v-model 双向绑定到页面查询参数
@使用示例
  <el-form inline>
    <user-filter v-model="query.userId" />
  </el-form>
  // fetchList 时透传 userId（普通用户为空，后端/网关会自动忽略）
  list.value = (await chatConfigApi.list({ ..., userId: query.userId || undefined })).list
-->
<template>
  <el-form-item v-if="isSuperAdmin" label="所属用户">
    <el-select
      :model-value="modelValue"
      placeholder="全部用户"
      clearable
      filterable
      style="width: 160px"
      @update:model-value="onChange"
      @clear="onChange('')"
    >
      <el-option v-for="u in users" :key="u.id" :label="u.username" :value="String(u.id)">
        <span>{{ u.username }}</span>
        <span v-if="u.nickname && u.nickname !== u.username" class="opt-sub">（{{ u.nickname }}）</span>
      </el-option>
    </el-select>
  </el-form-item>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { userApi, type UserVo } from '@/api/system/user'
import { useUserStore } from '@/stores/modules/user'
import config from '@/config'

const props = defineProps<{ modelValue?: string }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()

const userStore = useUserStore()
/** 仅超级管理员展示该筛选（与网关 isSuperAdmin 判定一致） */
const isSuperAdmin = computed(() => userStore.username === config.superAdmin)

const users = ref<UserVo[]>([])
const loading = ref(false)

const onChange = (value: string) => emit('update:modelValue', value ?? '')

onMounted(async () => {
  if (!isSuperAdmin.value) return
  loading.value = true
  try {
    const res = await userApi.getUserList({ page: 1, pageSize: 100 })
    users.value = res.list
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.opt-sub {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
</style>
