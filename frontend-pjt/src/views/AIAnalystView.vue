<script setup>
import { ref, nextTick } from 'vue'
import { Send, Sparkles, TrendingUp, BarChart3 } from '@lucide/vue'
import { useAuthStore } from '@/stores/auth'

const iconMap = { TrendingUp, BarChart3, Sparkles }
const authStore = useAuthStore()

const messages = ref([{
  id: '0',
  role: 'assistant',
  content: '안녕하세요! 저는 특허 데이터 기반 투자 분석 AI입니다.\n궁금한 기술 트렌드나 특허 관련 투자 인사이트를 질문해 주세요.',
  timestamp: new Date(),
  sources: []
}])

const suggestedQuestions = [
  { text: '최근 등록된 특허 기반으로 유망한 투자 분야를 알려줘', icon: 'TrendingUp', color: 'text-blue-500' },
  { text: '반도체 관련 특허 트렌드는 어떤가요?', icon: 'BarChart3', color: 'text-green-500' },
  { text: '배터리·에너지 분야 특허 동향을 분석해줘', icon: 'Sparkles', color: 'text-purple-500' },
]

const inputValue = ref('')
const isTyping = ref(false)
const messagesEnd = ref(null)

function formatTime(date) {
  return date.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' })
}

async function scrollToBottom() {
  await nextTick()
  messagesEnd.value?.scrollIntoView({ behavior: 'smooth' })
}

async function sendMessage(text) {
  const messageText = (text || inputValue.value).trim()
  if (!messageText) return

  messages.value.push({ id: Date.now().toString(), role: 'user', content: messageText, timestamp: new Date(), sources: [] })
  inputValue.value = ''
  isTyping.value = true
  await scrollToBottom()

  try {
    const res = await fetch('/api/chat/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${authStore.accessToken}`,
      },
      body: JSON.stringify({ message: messageText }),
    })
    const data = await res.json()
    messages.value.push({
      id: (Date.now() + 1).toString(),
      role: 'assistant',
      content: res.ok ? data.message : (data.error || '오류가 발생했습니다.'),
      timestamp: new Date(),
      sources: res.ok ? (data.sources || []) : [],
    })
  } catch {
    messages.value.push({
      id: (Date.now() + 1).toString(),
      role: 'assistant',
      content: '네트워크 오류가 발생했습니다. 잠시 후 다시 시도해주세요.',
      timestamp: new Date(),
      sources: [],
    })
  } finally {
    isTyping.value = false
    await scrollToBottom()
  }
}

function onKeyPress(e) {
  if (e.key === 'Enter') sendMessage()
}
</script>

<template>
  <div class="flex-1 flex flex-col bg-gray-50 h-full overflow-hidden">
    <div class="max-w-[1000px] w-full mx-auto flex flex-col h-full">

      <!-- Header -->
      <div class="bg-white border-b border-gray-200 p-4 sm:p-6">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 bg-gradient-to-br from-purple-500 to-purple-600 rounded-xl flex items-center justify-center">
            <Sparkles class="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 class="text-xl sm:text-2xl font-bold text-gray-900">AI 애널리스트</h1>
            <p class="text-sm text-gray-500">특허 데이터 기반 투자 인사이트</p>
          </div>
        </div>
      </div>

      <!-- Messages -->
      <div class="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4">
        <div
          v-for="message in messages"
          :key="message.id"
          :class="['flex', message.role === 'user' ? 'justify-end' : 'justify-start']"
        >
          <div :class="[
            'max-w-[85%] sm:max-w-[75%] rounded-2xl px-4 py-3',
            message.role === 'user'
              ? 'bg-blue-600 text-white'
              : 'bg-white border border-gray-200 text-gray-900'
          ]">
            <div v-if="message.role === 'assistant'" class="flex items-center gap-2 mb-2">
              <Sparkles class="w-4 h-4 text-purple-600" />
              <span class="text-xs font-medium text-purple-600">AI 애널리스트</span>
            </div>
            <p class="text-sm whitespace-pre-line leading-relaxed">{{ message.content }}</p>
            <div v-if="message.sources && message.sources.length" class="mt-3 pt-3 border-t border-gray-100 space-y-1">
              <p class="text-xs font-medium text-gray-500">참고 특허</p>
              <div v-for="(s, i) in message.sources" :key="i" class="text-xs text-gray-500">
                · {{ s.title }} <span class="text-gray-400">({{ s.company }}, {{ s.registerDate }})</span>
              </div>
            </div>
            <span :class="['text-xs mt-2 block', message.role === 'user' ? 'text-blue-200' : 'text-gray-400']">
              {{ formatTime(message.timestamp) }}
            </span>
          </div>
        </div>

        <!-- Typing indicator -->
        <div v-if="isTyping" class="flex justify-start">
          <div class="bg-white border border-gray-200 rounded-2xl px-4 py-3">
            <div class="flex items-center gap-2">
              <div class="flex gap-1">
                <div class="w-2 h-2 bg-gray-400 rounded-full animate-bounce"></div>
                <div class="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style="animation-delay:0.2s"></div>
                <div class="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style="animation-delay:0.4s"></div>
              </div>
              <span class="text-xs text-gray-500">AI가 답변을 생성하고 있습니다...</span>
            </div>
          </div>
        </div>

        <!-- Suggested questions (only when no user messages) -->
        <div v-if="messages.length === 1" class="space-y-3 pt-4">
          <p class="text-sm text-gray-600 font-medium">추천 질문:</p>
          <button
            v-for="(q, idx) in suggestedQuestions"
            :key="idx"
            @click="sendMessage(q.text)"
            class="w-full text-left bg-white border border-gray-200 rounded-xl p-4 hover:border-blue-300 hover:shadow-sm transition-all group"
          >
            <div class="flex items-start gap-3">
              <component :is="iconMap[q.icon]" :class="['w-5 h-5 flex-shrink-0 mt-0.5', q.color]" />
              <span class="text-sm text-gray-700 group-hover:text-gray-900">{{ q.text }}</span>
            </div>
          </button>
        </div>

        <div ref="messagesEnd"></div>
      </div>

      <!-- Input -->
      <div class="bg-white border-t border-gray-200 p-4">
        <div class="flex gap-2">
          <input
            type="text"
            v-model="inputValue"
            @keypress="onKeyPress"
            placeholder="질문을 입력하세요..."
            class="flex-1 px-4 py-3 border border-gray-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          />
          <button
            @click="sendMessage()"
            :disabled="!inputValue.trim()"
            class="px-4 sm:px-6 py-3 bg-blue-600 text-white rounded-xl hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition-colors flex items-center gap-2"
          >
            <Send class="w-5 h-5" />
            <span class="hidden sm:inline">전송</span>
          </button>
        </div>
      </div>

    </div>
  </div>
</template>
