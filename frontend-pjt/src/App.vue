<script setup>
import { ref, computed } from 'vue'
import { useRoute } from 'vue-router'
import { Menu } from '@lucide/vue'
import AppSidebar from '@/components/AppSidebar.vue'

const route = useRoute()
const sidebarOpen = ref(false)

const publicRoutes = ['/login', '/signup']
const showLayout = computed(() => !publicRoutes.includes(route.path))
</script>

<template>
  <!-- Auth pages: full-screen, no sidebar -->
  <router-view v-if="!showLayout" />

  <!-- App layout: sidebar + main content -->
  <div v-else class="flex h-screen overflow-hidden">
    <AppSidebar :is-open="sidebarOpen" @close="sidebarOpen = false" />

    <div class="flex-1 flex flex-col min-w-0 overflow-hidden">
      <!-- Mobile top bar -->
      <div class="lg:hidden flex items-center gap-3 px-4 py-3 bg-white border-b border-gray-200">
        <button
          @click="sidebarOpen = true"
          class="w-9 h-9 rounded-lg hover:bg-gray-100 flex items-center justify-center transition-colors"
        >
          <Menu class="w-5 h-5 text-gray-600" />
        </button>
        <span class="font-semibold text-gray-900">PATI</span>
      </div>

      <!-- Page content -->
      <div class="flex-1 overflow-hidden flex flex-col">
        <router-view />
      </div>
    </div>
  </div>
</template>
