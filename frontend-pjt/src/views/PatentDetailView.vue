<script setup>
import { ref, onMounted, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft } from '@lucide/vue'
import { useAuthStore } from '@/stores/auth'
import {
  Chart,
  LineController, LineElement, PointElement,
  LinearScale, CategoryScale, Filler, Tooltip,
} from 'chart.js'

Chart.register(LineController, LineElement, PointElement, LinearScale, CategoryScale, Filler, Tooltip)

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const patent = ref(null)
const loading = ref(true)
const error = ref('')
const chartCanvas = ref(null)
let chartInstance = null

onMounted(async () => {
  try {
    const res = await fetch(`/api/recommand/patents/${route.params.id}/`, {
      headers: { Authorization: `Bearer ${authStore.accessToken}` },
    })
    if (!res.ok) {
      error.value = res.status === 404 ? '특허 정보를 찾을 수 없습니다.' : '데이터를 불러오지 못했습니다.'
      return
    }
    patent.value = await res.json()
  } catch {
    error.value = '네트워크 오류가 발생했습니다.'
  } finally {
    loading.value = false
  }
})

// 데이터가 세팅된 뒤 canvas가 DOM에 마운트되면 차트 초기화
watch(patent, async (val) => {
  if (!val?.price_history?.length) return
  await nextTick()
  if (!chartCanvas.value) return
  if (chartInstance) { chartInstance.destroy(); chartInstance = null }

  const history = val.price_history
  const labels = history.map(d => d.trade_date)
  const data = history.map(d => d.change_pct_from_disclosure ?? 0)
  const lastVal = data[data.length - 1]
  const isPositive = lastVal >= 0
  const color = isPositive ? '#10b981' : '#ef4444'
  const bgColor = isPositive ? 'rgba(16,185,129,0.08)' : 'rgba(239,68,68,0.08)'

  chartInstance = new Chart(chartCanvas.value, {
    type: 'line',
    data: {
      labels,
      datasets: [{
        label: '공시일 대비 등락률',
        data,
        borderColor: color,
        backgroundColor: bgColor,
        borderWidth: 2,
        fill: true,
        tension: 0.3,
        pointRadius: 5,
        pointHoverRadius: 7,
        pointBackgroundColor: color,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => `${ctx.parsed.y >= 0 ? '+' : ''}${ctx.parsed.y.toFixed(2)}%`,
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { font: { size: 11 } },
        },
        y: {
          grid: { color: 'rgba(0,0,0,0.05)' },
          ticks: {
            font: { size: 11 },
            callback: v => `${v >= 0 ? '+' : ''}${v}%`,
          },
        },
      },
    },
  })
})
</script>

<template>
  <div class="flex-1 overflow-auto bg-gray-50">

    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center h-full">
      <p class="text-gray-400">로딩 중...</p>
    </div>

    <!-- Error -->
    <div v-else-if="error" class="flex items-center justify-center h-full">
      <p class="text-gray-500">{{ error }}</p>
    </div>

    <!-- Content -->
    <div v-else class="max-w-[800px] mx-auto p-4 sm:p-6 lg:p-8 space-y-6">

      <!-- Back -->
      <button
        @click="router.back()"
        class="flex items-center gap-2 text-sm text-gray-500 hover:text-gray-700"
      >
        <ArrowLeft class="w-4 h-4" /> 목록으로
      </button>

      <!-- Detail Card -->
      <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 space-y-5">

        <!-- Title -->
        <div class="flex items-start gap-3">
          <div class="w-10 h-10 bg-blue-50 rounded-lg flex items-center justify-center flex-shrink-0">
            <svg class="w-6 h-6 text-blue-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
          </div>
          <div>
            <p class="text-xs text-gray-400 mb-1">KIPRIS 등록특허</p>
            <h2 class="text-xl sm:text-2xl font-bold text-gray-900">{{ patent.invention_title }}</h2>
          </div>
        </div>

        <!-- Meta -->
        <div class="grid grid-cols-2 sm:grid-cols-3 gap-4 text-sm">
          <div>
            <p class="text-xs text-gray-400 mb-0.5">출원인</p>
            <p class="font-medium text-gray-800">{{ patent.applicant_name || '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-gray-400 mb-0.5">등록번호</p>
            <p class="font-medium text-gray-800">{{ patent.register_number || '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-gray-400 mb-0.5">등록상태</p>
            <p class="font-medium text-gray-800">{{ patent.register_status || '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-gray-400 mb-0.5">등록일</p>
            <p class="font-medium text-gray-800">{{ patent.register_date || '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-gray-400 mb-0.5">공개일</p>
            <p class="font-medium text-gray-800">{{ patent.open_date || '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-gray-400 mb-0.5">출원번호</p>
            <p class="font-medium text-gray-800">{{ patent.application_number || '-' }}</p>
          </div>
        </div>

        <!-- IPC -->
        <div v-if="patent.ipc_number">
          <p class="text-xs text-gray-400 mb-2">IPC 분류</p>
          <div class="flex flex-wrap gap-2">
            <span
              v-for="code in patent.ipc_number.split('|').map(s => s.trim()).filter(Boolean)"
              :key="code"
              class="text-xs font-medium text-blue-600 bg-blue-50 px-3 py-1 rounded-full"
            >
              {{ code }}
            </span>
          </div>
        </div>

        <!-- Abstract -->
        <div>
          <p class="text-xs text-gray-400 mb-2">초록 (ABSTRACT)</p>
          <p class="text-sm text-gray-700 leading-relaxed">{{ patent.abstract || '초록 정보가 없습니다.' }}</p>
        </div>

        <!-- Matched Stock -->
        <button
          v-if="patent.matched_stock_name"
          @click="router.push(`/stocks/${patent.matched_stock_code}?name=${encodeURIComponent(patent.matched_stock_name)}&reason=${encodeURIComponent(patent.invention_title)}`)"
          class="w-full flex items-center gap-2 p-3 bg-emerald-50 rounded-xl border border-emerald-100 hover:border-emerald-300 transition-colors text-left"
        >
          <span class="text-xs text-emerald-600 font-medium">매칭 종목</span>
          <span class="text-sm font-semibold text-emerald-800">{{ patent.matched_stock_name }}</span>
          <span class="text-xs text-emerald-500">{{ patent.matched_stock_code }}</span>
        </button>

      </div>

      <!-- Price History Chart -->
      <div v-if="patent.price_history?.length" class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
        <div class="mb-4">
          <h3 class="text-base font-semibold text-gray-900">공시 이후 주가 변동</h3>
          <p class="text-xs text-gray-400 mt-0.5">
            {{ patent.matched_stock_name }} · 등록일({{ patent.register_date }}) 종가 기준 등락률
          </p>
        </div>
        <!-- 최종 등락률 요약 -->
        <div class="flex items-center gap-3 mb-5">
          <span
            :class="[
              'text-2xl font-bold',
              patent.price_history.at(-1).change_pct_from_disclosure >= 0
                ? 'text-emerald-600' : 'text-red-500'
            ]"
          >
            {{ patent.price_history.at(-1).change_pct_from_disclosure >= 0 ? '+' : '' }}{{ patent.price_history.at(-1).change_pct_from_disclosure?.toFixed(2) }}%
          </span>
          <span class="text-xs text-gray-400">
            {{ patent.price_history.at(-1).trade_date }} 기준
          </span>
        </div>
        <div class="h-[220px]">
          <canvas ref="chartCanvas"></canvas>
        </div>
        <!-- 일별 상세 테이블 -->
        <div class="mt-5 divide-y divide-gray-50">
          <div class="grid grid-cols-4 gap-2 py-2 text-xs text-gray-400 font-medium">
            <span>날짜</span><span class="text-right">종가</span>
            <span class="text-right">거래량</span><span class="text-right">등락률</span>
          </div>
          <div
            v-for="row in patent.price_history"
            :key="row.trade_date"
            class="grid grid-cols-4 gap-2 py-2 text-xs text-gray-700"
          >
            <span>{{ row.trade_date }}</span>
            <span class="text-right font-medium">{{ Number(row.close).toLocaleString() }}원</span>
            <span class="text-right text-gray-400">{{ Number(row.volume).toLocaleString() }}</span>
            <span
              :class="[
                'text-right font-semibold',
                row.change_pct_from_disclosure >= 0 ? 'text-emerald-600' : 'text-red-500'
              ]"
            >
              {{ row.change_pct_from_disclosure >= 0 ? '+' : '' }}{{ row.change_pct_from_disclosure?.toFixed(2) }}%
            </span>
          </div>
        </div>
      </div>

    </div>
  </div>
</template>
