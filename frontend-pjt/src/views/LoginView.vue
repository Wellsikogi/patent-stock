<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { Lightbulb, LogIn } from '@lucide/vue'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const username = ref('')
const password = ref('')
const error = ref('')
const isLoading = ref(false)

function clearError() {
  error.value = ''
}

async function handleSubmit() {
  if (!username.value || !password.value) {
    error.value = '아이디와 비밀번호를 입력해주세요.'
    return
  }

  isLoading.value = true
  error.value = ''

  try {
    const res = await fetch('/api/users/login/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: username.value, password: password.value }),
    })

    const data = await res.json()

    if (res.ok) {
      authStore.login(data.access, username.value)
      router.push('/dashboard')
      return
    }

    // SimpleJWT 실패: { detail: '...' }
    error.value = data.detail || '아이디 또는 비밀번호가 올바르지 않습니다.'
  } catch {
    error.value = '서버에 연결할 수 없습니다. 잠시 후 다시 시도해주세요.'
  } finally {
    isLoading.value = false
  }
}
</script>

<template>
  <div class="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 via-white to-indigo-50 p-4">
    <div class="w-full max-w-md">
      <!-- Logo and Title -->
      <div class="text-center mb-8">
        <div class="inline-flex items-center justify-center w-16 h-16 bg-gradient-to-br from-blue-500 to-blue-600 rounded-2xl mb-4">
          <Lightbulb class="w-10 h-10 text-white" />
        </div>
        <h1 class="text-3xl font-bold text-gray-900 mb-2">PATI</h1>
        <p class="text-gray-600">특허 기반 투자 인사이트 플랫폼</p>
      </div>

      <!-- Login Form -->
      <div class="bg-white rounded-2xl shadow-lg border border-gray-200 p-8">
        <h2 class="text-xl font-semibold text-gray-900 mb-6">로그인</h2>

        <form @submit.prevent="handleSubmit" class="space-y-4">
          <div>
            <label for="username" class="block text-sm font-medium text-gray-700 mb-2">아이디</label>
            <input
              id="username"
              type="text"
              v-model="username"
              @input="clearError"
              class="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              placeholder="아이디를 입력하세요"
            />
          </div>

          <div>
            <label for="password" class="block text-sm font-medium text-gray-700 mb-2">비밀번호</label>
            <input
              id="password"
              type="password"
              v-model="password"
              @input="clearError"
              class="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              placeholder="비밀번호를 입력하세요"
            />
          </div>

          <div v-if="error" class="p-3 bg-red-50 border border-red-200 rounded-lg">
            <p class="text-sm text-red-600">{{ error }}</p>
          </div>

          <button
            type="submit"
            :disabled="isLoading"
            class="w-full flex items-center justify-center gap-2 px-4 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-blue-400 disabled:cursor-not-allowed transition-colors font-medium"
          >
            <LogIn class="w-5 h-5" />
            {{ isLoading ? '로그인 중...' : '로그인' }}
          </button>

          <button
            type="button"
            @click="router.push('/signup')"
            class="w-full px-4 py-3 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors font-medium"
          >
            회원가입
          </button>
        </form>

      </div>

      <div class="mt-8 text-center">
        <p class="text-sm text-gray-500">© 2026 PATI. All rights reserved.</p>
      </div>
    </div>
  </div>
</template>
