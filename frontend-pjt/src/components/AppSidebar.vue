<script setup>
import { useRouter, useRoute } from 'vue-router'
import { Lightbulb, LayoutDashboard, FlaskConical, Sparkles, User, X, ChevronRight } from '@lucide/vue'
import { useAuthStore } from '@/stores/auth'

const props = defineProps({
  isOpen: { type: Boolean, default: false }
})
const emit = defineEmits(['close'])

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

function navigate(path) {
  router.push(path)
  emit('close')
}

function isActive(path) {
  return route.path === path || route.path.startsWith(path + '/')
}
</script>

<template>
  <!-- Overlay for mobile -->
  <div
    v-if="isOpen"
    class="fixed inset-0 bg-black/50 z-40 lg:hidden"
    @click="emit('close')"
  />

  <!-- Sidebar -->
  <div :class="[
    'fixed lg:static inset-y-0 left-0 z-50',
    'w-64 h-screen bg-white border-r border-gray-200 flex flex-col',
    'transform transition-transform duration-300 ease-in-out',
    isOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
  ]">
    <!-- Logo -->
    <div class="p-6 border-b border-gray-200">
      <div class="flex items-center justify-between">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 bg-gradient-to-br from-blue-500 to-blue-600 rounded-xl flex items-center justify-center">
            <Lightbulb class="w-6 h-6 text-white" />
          </div>
          <span class="text-xl font-semibold text-gray-900">PATI</span>
        </div>
        <button
          @click="emit('close')"
          class="lg:hidden w-8 h-8 rounded-lg hover:bg-gray-100 flex items-center justify-center transition-colors"
        >
          <X class="w-5 h-5 text-gray-600" />
        </button>
      </div>
    </div>

    <!-- Navigation -->
    <nav class="flex-1 p-4">
      <div class="space-y-1">
        <button
          @click="navigate('/dashboard')"
          :class="[
            'w-full flex items-center gap-3 px-4 py-3 rounded-lg transition-colors',
            isActive('/dashboard') ? 'bg-blue-50 text-blue-600 hover:bg-blue-100' : 'text-gray-600 hover:bg-gray-50'
          ]"
        >
          <LayoutDashboard class="w-5 h-5" />
          <span class="font-medium">인사이트 대시보드</span>
        </button>

        <button
          @click="navigate('/patents')"
          :class="[
            'w-full flex items-center gap-3 px-4 py-3 rounded-lg transition-colors',
            isActive('/patents') ? 'bg-blue-50 text-blue-600 hover:bg-blue-100' : 'text-gray-600 hover:bg-gray-50'
          ]"
        >
          <FlaskConical class="w-5 h-5" />
          <span class="font-medium">분야별 특허 분석</span>
        </button>

        <button
          @click="navigate('/ai')"
          :class="[
            'w-full flex items-center gap-3 px-4 py-3 rounded-lg transition-colors',
            isActive('/ai') ? 'bg-blue-50 text-blue-600 hover:bg-blue-100' : 'text-gray-600 hover:bg-gray-50'
          ]"
        >
          <Sparkles class="w-5 h-5" />
          <span class="font-medium">AI 애널리스트</span>
        </button>
      </div>
    </nav>

    <!-- User Profile -->
    <div class="p-4 border-t border-gray-200">
      <button
        @click="navigate('/mypage')"
        :class="[
          'w-full flex items-center gap-3 px-3 py-2 rounded-xl transition-colors',
          isActive('/mypage') ? 'bg-blue-50' : 'hover:bg-gray-50'
        ]"
      >
        <div class="w-10 h-10 bg-gradient-to-br from-gray-700 to-gray-800 rounded-full flex items-center justify-center flex-shrink-0">
          <User class="w-5 h-5 text-white" />
        </div>
        <div class="flex-1 text-left">
          <div :class="['text-sm font-medium', isActive('/mypage') ? 'text-blue-600' : 'text-gray-900']">
            {{ authStore.userName || '관통프로젝트' }}
          </div>
          <div class="text-xs text-gray-500">마이페이지</div>
        </div>
        <ChevronRight :class="['w-4 h-4', isActive('/mypage') ? 'text-blue-400' : 'text-gray-300']" />
      </button>
    </div>
  </div>
</template>
