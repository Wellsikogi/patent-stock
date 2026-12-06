<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { Lightbulb, UserPlus, ChevronDown } from '@lucide/vue'
const router = useRouter()

const fieldOptions = [
  { value: '전기·전자', label: '전기·전자' },
  { value: 'IT 서비스', label: 'IT 서비스' },
  { value: '제약', label: '제약' },
  { value: '화학', label: '화학' },
  { value: '기계·장비', label: '기계·장비' },
  { value: '운송장비·부품', label: '운송장비·부품' },
]

const username = ref('')
const email = ref('')
const password = ref('')
const confirmPassword = ref('')
const interests1 = ref('')
const interests2 = ref('')
const error = ref('')
const isLoading = ref(false)

function clearError() {
  error.value = ''
}

async function handleSubmit() {
  if (!username.value || !password.value || !confirmPassword.value) {
    error.value = '모든 필수 항목을 입력해주세요.'
    return
  }
  if (password.value !== confirmPassword.value) {
    error.value = '비밀번호가 일치하지 않습니다.'
    return
  }
  if (password.value.length < 8) {
    error.value = '비밀번호는 최소 8자 이상이어야 합니다.'
    return
  }

  // 둘 다 '없음'이면 빈 배열, 아니면 'none' 제외하고 배열로 묶어 전송
  const interestsList = [interests1.value, interests2.value].filter(v => v !== '')

  isLoading.value = true
  error.value = ''

  try {
    const res = await fetch('/api/users/register/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        username: username.value,
        email: email.value,
        password: password.value,
        password2: confirmPassword.value,
        interests: interestsList,
      }),
    })

    if (res.ok) {
      router.push('/login')
      return
    }

    // Django DRF 에러: { field: ['메시지', ...] } 또는 { detail: '메시지' }
    const data = await res.json()
    const first = Object.values(data)[0]
    error.value = Array.isArray(first) ? first[0] : String(first)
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

      <!-- Signup Form -->
      <div class="bg-white rounded-2xl shadow-lg border border-gray-200 p-8">
        <h2 class="text-xl font-semibold text-gray-900 mb-6">회원가입</h2>

        <form @submit.prevent="handleSubmit" class="space-y-4">
          <div>
            <label for="username" class="block text-sm font-medium text-gray-700 mb-2">
              아이디 <span class="text-red-500">*</span>
            </label>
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
            <label for="email" class="block text-sm font-medium text-gray-700 mb-2">
              이메일
            </label>
            <input
              id="email"
              type="email"
              v-model="email"
              @input="clearError"
              class="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              placeholder="이메일을 입력하세요 (선택)"
            />
          </div>

          <div>
            <label for="password" class="block text-sm font-medium text-gray-700 mb-2">
              비밀번호 <span class="text-red-500">*</span>
            </label>
            <input
              id="password"
              type="password"
              v-model="password"
              @input="clearError"
              class="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              placeholder="비밀번호를 입력하세요 (최소 8자)"
            />
          </div>

          <div>
            <label for="confirmPassword" class="block text-sm font-medium text-gray-700 mb-2">
              비밀번호 확인 <span class="text-red-500">*</span>
            </label>
            <input
              id="confirmPassword"
              type="password"
              v-model="confirmPassword"
              @input="clearError"
              class="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              placeholder="비밀번호를 다시 입력하세요"
            />
          </div>

          <div>
            <label for="interests1" class="block text-sm font-medium text-gray-700 mb-2">
              관심 분야 1
            </label>
            <div class="relative">
              <select
                id="interests1"
                v-model="interests1"
                @change="clearError"
                class="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent appearance-none bg-white cursor-pointer"
              >
                <option value="">선택하지 않음</option>
                <option v-for="opt in fieldOptions" :key="opt.value" :value="opt.value">
                  {{ opt.label }}
                </option>
              </select>
              <ChevronDown class="absolute right-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400 pointer-events-none" />
            </div>
          </div>

          <div>
            <label for="interests2" class="block text-sm font-medium text-gray-700 mb-2">
              관심 분야 2
            </label>
            <div class="relative">
              <select
                id="interests2"
                v-model="interests2"
                @change="clearError"
                class="w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent appearance-none bg-white cursor-pointer"
              >
                <option value="">선택하지 않음</option>
                <option v-for="opt in fieldOptions" :key="opt.value" :value="opt.value">
                  {{ opt.label }}
                </option>
              </select>
              <ChevronDown class="absolute right-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400 pointer-events-none" />
            </div>
          </div>

          <div v-if="error" class="p-3 bg-red-50 border border-red-200 rounded-lg">
            <p class="text-sm text-red-600">{{ error }}</p>
          </div>

          <button
            type="submit"
            :disabled="isLoading"
            class="w-full flex items-center justify-center gap-2 px-4 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-blue-400 disabled:cursor-not-allowed transition-colors font-medium"
          >
            <UserPlus class="w-5 h-5" />
            {{ isLoading ? '처리 중...' : '회원가입' }}
          </button>

          <button
            type="button"
            @click="router.push('/login')"
            class="w-full px-4 py-3 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors font-medium"
          >
            로그인으로 돌아가기
          </button>
        </form>
      </div>

      <div class="mt-8 text-center">
        <p class="text-sm text-gray-500">© 2026 PATI. All rights reserved.</p>
      </div>
    </div>
  </div>
</template>
