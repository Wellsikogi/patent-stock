<script setup>
import { ref, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Clock } from '@lucide/vue'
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

const stockName = route.query.name || route.params.code
const reason = route.query.reason || ''

const price = ref(null)
const loading = ref(true)
const error = ref('')

// 실시간 거래가 그래프(당일) — 1분봉(stock_ohlcv_1min) 시계열을 기본으로 그리고,
// 이후 들어오는 체결 tick을 같은 시간축(UTC ISO 문자열)에 이어붙여 그래프를 갱신한다.
const intraday = ref([])
const chartCanvas = ref(null)
let chartInstance = null

function formatWindowTime(ts) {
  return ts.length >= 16 ? ts.slice(11, 16) : ts
}

function renderChart() {
  if (!chartCanvas.value || intraday.value.length === 0) return
  const labels = intraday.value.map((d) => formatWindowTime(d.window_start))
  const data = intraday.value.map((d) => Number(d.price))
  const isPositive = data[data.length - 1] >= data[0]
  const color = isPositive ? '#ef4444' : '#3b82f6'
  const bgColor = isPositive ? 'rgba(239,68,68,0.08)' : 'rgba(59,130,246,0.08)'

  if (chartInstance) {
    chartInstance.data.labels = labels
    chartInstance.data.datasets[0].data = data
    chartInstance.data.datasets[0].borderColor = color
    chartInstance.data.datasets[0].backgroundColor = bgColor
    chartInstance.data.datasets[0].pointBackgroundColor = color
    chartInstance.update()
    return
  }

  chartInstance = new Chart(chartCanvas.value, {
    type: 'line',
    data: {
      labels,
      datasets: [{
        label: '거래가',
        data,
        borderColor: color,
        backgroundColor: bgColor,
        borderWidth: 2,
        fill: true,
        tension: 0.3,
        pointRadius: 0,
        pointHoverRadius: 4,
        pointBackgroundColor: color,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (ctx) => `${Number(ctx.parsed.y).toLocaleString()}원`,
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { font: { size: 11 }, maxTicksLimit: 8 },
        },
        y: {
          grid: { color: 'rgba(0,0,0,0.05)' },
          ticks: {
            font: { size: 11 },
            callback: (v) => Number(v).toLocaleString(),
          },
        },
      },
    },
  })
}

watch(intraday, async () => {
  await nextTick()
  renderChart()
}, { deep: true })

// 실시간 체결(tick) — Kafka(test-topic) -> ws_tick_server -> 웹소켓 중계
const ticks = ref([])
const tickConnected = ref(false)
let ws = null

function formatTradeTime(t) {
  if (!t || t.length !== 6) return t
  return `${t.slice(0, 2)}:${t.slice(2, 4)}:${t.slice(4, 6)}`
}

function connectTickSocket() {
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
  ws = new WebSocket(`${protocol}//${location.host}/ws/ticks/${route.params.code}`)
  ws.onopen = () => { tickConnected.value = true }
  ws.onclose = () => { tickConnected.value = false }
  ws.onerror = () => { tickConnected.value = false }
  ws.onmessage = (event) => {
    const tick = JSON.parse(event.data)
    ticks.value.unshift(tick)
    if (ticks.value.length > 20) ticks.value.length = 20

    // 그래프에도 같은 체결가를 실시간으로 이어붙인다(시간축은 1분봉과 동일하게 UTC ISO).
    intraday.value = [
      ...intraday.value,
      { window_start: new Date().toISOString().slice(0, 19), price: tick.price, volume: tick.volume },
    ].slice(-300)
  }
}

onMounted(async () => {
  connectTickSocket()
  const headers = { Authorization: `Bearer ${authStore.accessToken}` }
  try {
    const res = await fetch(`/api/recommand/stocks/${route.params.code}/price/`, { headers })
    if (!res.ok) {
      error.value = res.status === 404 ? '실시간 가격 데이터가 없는 종목입니다.' : '데이터를 불러오지 못했습니다.'
      return
    }
    price.value = await res.json()
  } catch {
    error.value = '네트워크 오류가 발생했습니다.'
  } finally {
    loading.value = false
  }

  try {
    const intradayRes = await fetch(`/api/recommand/stocks/${route.params.code}/intraday/`, { headers })
    if (intradayRes.ok) intraday.value = await intradayRes.json()
  } catch {
    // 그래프는 부가 정보라 실패해도 페이지 전체를 에러로 만들지 않는다.
  }
})

onUnmounted(() => {
  ws?.close()
})
</script>

<template>
  <div class="flex-1 overflow-auto">
    <div class="max-w-[1600px] mx-auto p-4 sm:p-6 lg:p-8 space-y-4 sm:space-y-6">

      <!-- Header Card -->
      <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
        <button
          @click="router.back()"
          class="flex items-center gap-2 text-gray-600 hover:text-gray-900 mb-4 transition-colors"
        >
          <div class="w-8 h-8 rounded-lg bg-gray-100 hover:bg-gray-200 flex items-center justify-center">
            <ArrowLeft class="w-4 h-4" />
          </div>
          <span class="text-sm font-medium">돌아가기</span>
        </button>

        <div class="flex items-start justify-between">
          <div>
            <div class="flex flex-wrap items-center gap-2 sm:gap-3 mb-2">
              <h1 class="text-2xl sm:text-3xl font-bold text-gray-900">{{ stockName }}</h1>
              <span class="text-base sm:text-lg text-gray-500">{{ route.params.code }}</span>
              <span v-if="reason" class="px-3 py-1 bg-red-50 text-red-600 text-xs font-medium rounded-full border border-red-200">
                특허 공시 감지
              </span>
            </div>

            <div v-if="loading" class="text-sm text-gray-400">현재가 조회 중...</div>
            <div v-else-if="error" class="text-sm text-gray-400">{{ error }}</div>
            <div v-else class="flex flex-wrap items-baseline gap-2 sm:gap-3 mb-3">
              <span class="text-3xl sm:text-4xl lg:text-5xl font-bold text-gray-900">
                {{ Number(price.price).toLocaleString() }}원
              </span>
              <span class="text-sm text-gray-400">거래량 {{ Number(price.volume).toLocaleString() }}</span>
            </div>
            <p v-if="!loading && !error" class="text-xs text-gray-400">{{ price.as_of }} 기준 (Kafka → Flink 1분 윈도우)</p>

            <p v-if="reason" class="text-sm text-gray-600 mt-2">{{ reason }}</p>
          </div>
        </div>
      </div>

      <!-- Chart + Tick Placeholder -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-4 sm:gap-6">
        <div class="lg:col-span-2 bg-white rounded-2xl p-4 sm:p-6 shadow-sm border border-gray-100">
          <h2 class="text-base sm:text-lg font-semibold text-gray-900 mb-6">실시간 거래가 그래프 (당일)</h2>
          <div
            v-if="intraday.length === 0"
            class="h-[300px] sm:h-[350px] lg:h-[400px] flex flex-col items-center justify-center gap-3 bg-gray-50 rounded-xl border border-dashed border-gray-200"
          >
            <Clock class="w-8 h-8 text-gray-300" />
            <p class="text-sm text-gray-400 font-medium">데이터 준비 중</p>
            <p class="text-xs text-gray-300">1분봉이 쌓이면 표시됩니다</p>
          </div>
          <div v-else class="h-[300px] sm:h-[350px] lg:h-[400px]">
            <canvas ref="chartCanvas"></canvas>
          </div>
        </div>

        <div class="lg:col-span-1 bg-white rounded-2xl p-4 sm:p-6 shadow-sm border border-gray-100">
          <div class="flex items-center justify-between mb-6">
            <h2 class="text-base sm:text-lg font-semibold text-gray-900">실시간 체결 (Tick)</h2>
            <span
              :class="[
                'text-xs px-2 py-0.5 rounded-full border',
                tickConnected ? 'bg-emerald-50 text-emerald-600 border-emerald-200' : 'bg-gray-50 text-gray-400 border-gray-200'
              ]"
            >
              {{ tickConnected ? '실시간 연결됨' : '연결 대기' }}
            </span>
          </div>
          <div
            v-if="ticks.length === 0"
            class="flex flex-col items-center justify-center h-[280px] sm:h-[330px] lg:h-[380px] gap-3 bg-gray-50 rounded-xl border border-dashed border-gray-200"
          >
            <Clock class="w-8 h-8 text-gray-300" />
            <p class="text-sm text-gray-400 font-medium">체결 대기 중...</p>
            <p class="text-xs text-gray-300">Kafka 체결가 수신 시 표시됩니다</p>
          </div>
          <div v-else class="h-[280px] sm:h-[330px] lg:h-[380px] overflow-y-auto divide-y divide-gray-50">
            <div
              v-for="(t, i) in ticks"
              :key="i"
              class="flex items-center justify-between py-2 text-xs"
            >
              <span class="text-gray-400">{{ formatTradeTime(t.trade_time) }}</span>
              <span :class="['font-semibold', t.change >= 0 ? 'text-red-500' : 'text-blue-500']">
                {{ Number(t.price).toLocaleString() }}
              </span>
              <span class="text-gray-400">{{ Number(t.volume).toLocaleString() }}</span>
            </div>
          </div>
        </div>
      </div>

    </div>
  </div>
</template>
