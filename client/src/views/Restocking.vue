<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <label class="budget-label" for="budget-slider">
          {{ t('restocking.budget') }}: <strong>{{ formatUsd(budget) }}</strong>
        </label>
        <input
          id="budget-slider"
          class="budget-slider"
          type="range"
          min="0"
          max="50000"
          step="500"
          v-model.number="budget"
        />
      </div>

      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ formatUsd(budget) }}</div>
        </div>
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.plannedSpend') }}</div>
          <div class="stat-value">{{ formatUsd(totalCost) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ formatUsd(remaining) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.maxLeadTime') }}</div>
          <div class="stat-value">{{ maxLeadTime }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendedItems') }} ({{ recommendations.length }})</h3>
          <button
            type="button"
            class="place-order-btn"
            :disabled="recommendations.length === 0 || submitting || orderResult !== null"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="orderResult" class="notice notice-success">
          {{ t('restocking.orderPlaced', { orderNumber: orderResult.order_number, date: formatDate(orderResult.expected_delivery) }) }}
          <router-link to="/orders">{{ t('restocking.viewOrders') }}</router-link>
        </div>
        <div v-if="submitError" class="notice notice-error">{{ submitError }}</div>

        <div v-if="recommendations.length === 0" class="empty-state">
          {{ t('restocking.noRecommendations') }}
        </div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th class="num">{{ t('restocking.table.shortfall') }}</th>
                <th class="num">{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.lineTotal') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in recommendations" :key="row.item_sku">
                <td><strong>{{ row.item_sku }}</strong></td>
                <td>{{ row.item_name }}</td>
                <td>
                  <span :class="['badge', row.trend]">{{ t(`trends.${row.trend}`) }}</span>
                </td>
                <td class="num">{{ row.shortfall }}</td>
                <td class="num">
                  <strong>{{ row.quantity }}</strong>
                  <span v-if="row.partial" class="partial-tag">{{ t('restocking.partial') }}</span>
                </td>
                <td class="num">{{ formatUsd(row.unit_cost, 2) }}</td>
                <td class="num"><strong>{{ formatUsd(row.line_total, 2) }}</strong></td>
                <td class="num">{{ t('restocking.days', { count: row.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale } = useI18n()

    const loading = ref(true)
    const error = ref(null)
    const forecasts = ref([])

    // Budget is always held in USD (what the server expects); only display is converted.
    const budget = ref(25000)

    const submitting = ref(false)
    const submitError = ref(null)
    const orderResult = ref(null)

    // Once an order is placed, the button stays disabled until the plan changes,
    // so a second click can't submit the same order twice. Moving the slider
    // clears the confirmation because it no longer describes the plan shown.
    watch(budget, () => {
      orderResult.value = null
      submitError.value = null
    })

    const loadForecasts = async () => {
      try {
        loading.value = true
        error.value = null
        forecasts.value = await api.getDemandForecasts()
      } catch (err) {
        error.value = 'Failed to load demand forecasts: ' + err.message
        console.error('Load error:', err)
      } finally {
        loading.value = false
      }
    }

    // Priority-fill recommendation.
    // 1. shortfall = forecast - current demand (items with no shortfall are dropped).
    // 2. Order: increasing trend first, then larger shortfall, then SKU ascending
    //    (deterministic tiebreak when shortfalls are equal).
    // 3. Walk the list spending the budget. Money is tracked in integer cents
    //    to avoid floating-point drift.
    const recommendations = computed(() => {
      const candidates = forecasts.value
        .map(f => ({
          item_sku: f.item_sku,
          item_name: f.item_name,
          trend: f.trend,
          shortfall: Math.max(0, f.forecasted_demand - f.current_demand),
          unit_cost: f.unit_cost,
          lead_time_days: f.lead_time_days
        }))
        .filter(c => c.shortfall > 0)
        .sort((a, b) => {
          const aInc = String(a.trend).toLowerCase() === 'increasing' ? 0 : 1
          const bInc = String(b.trend).toLowerCase() === 'increasing' ? 0 : 1
          if (aInc !== bInc) return aInc - bInc
          if (a.shortfall !== b.shortfall) return b.shortfall - a.shortfall
          return a.item_sku < b.item_sku ? -1 : a.item_sku > b.item_sku ? 1 : 0
        })

      let remainingCents = Math.round(budget.value * 100)
      const rows = []

      for (const c of candidates) {
        const unitCents = Math.round(c.unit_cost * 100)
        if (unitCents <= 0) continue
        const fullCents = unitCents * c.shortfall

        if (fullCents <= remainingCents) {
          // Full shortfall fits in the remaining budget.
          rows.push({ ...c, quantity: c.shortfall, line_total: fullCents / 100, partial: false })
          remainingCents -= fullCents
        } else {
          // First item that does not fit: buy as many whole units as we can afford
          // (flagged partial), then STOP. Strict priority means cheaper,
          // lower-priority items must not jump ahead of this one.
          const qty = Math.floor(remainingCents / unitCents)
          if (qty > 0) {
            rows.push({ ...c, quantity: qty, line_total: (qty * unitCents) / 100, partial: true })
          }
          break
        }
      }

      return rows
    })

    // Sum in cents, convert once at the end.
    const totalCost = computed(() =>
      recommendations.value.reduce((sum, r) => sum + Math.round(r.line_total * 100), 0) / 100
    )
    const remaining = computed(() => Math.round(budget.value * 100 - totalCost.value * 100) / 100)
    const maxLeadTime = computed(() =>
      recommendations.value.reduce((max, r) => Math.max(max, r.lead_time_days), 0)
    )

    const formatUsd = (amount, decimals = 0) =>
      decimals > 0
        ? formatCurrencyWithDecimals(amount, currentCurrency.value, decimals)
        : formatCurrency(amount, currentCurrency.value)

    const formatDate = (value) => {
      const d = new Date(value)
      if (isNaN(d.getTime())) return value
      // Date-only strings parse as UTC; format in UTC so the day does not shift.
      return d.toLocaleDateString(currentLocale.value === 'ja' ? 'ja-JP' : 'en-US', {
        year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC'
      })
    }

    const placeOrder = async () => {
      if (recommendations.value.length === 0 || submitting.value || orderResult.value) return
      submitting.value = true
      submitError.value = null
      orderResult.value = null
      try {
        orderResult.value = await api.createRestockOrder({
          budget: budget.value,
          lines: recommendations.value.map(r => ({ item_sku: r.item_sku, quantity: r.quantity }))
        })
      } catch (err) {
        // Prefer the server's message; recommendations are kept so the user can retry.
        const detail = err.response?.data?.detail
        submitError.value = typeof detail === 'string' ? detail : t('restocking.orderFailed')
        console.error('Place order error:', err)
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadForecasts)

    return {
      t,
      loading,
      error,
      budget,
      recommendations,
      totalCost,
      remaining,
      maxLeadTime,
      submitting,
      submitError,
      orderResult,
      formatUsd,
      formatDate,
      placeOrder
    }
  }
}
</script>

<style scoped>
.budget-card {
  padding: 1.25rem 1.5rem;
  margin-bottom: 1.5rem;
}

.budget-label {
  display: block;
  font-size: 0.875rem;
  color: #64748b;
  margin-bottom: 0.75rem;
}

.budget-label strong {
  color: #0f172a;
  font-size: 1rem;
}

.budget-slider {
  width: 100%;
  accent-color: #3b82f6;
}

.num {
  text-align: right;
}

.partial-tag {
  display: inline-block;
  margin-left: 0.5rem;
  padding: 0.125rem 0.5rem;
  font-size: 0.688rem;
  font-weight: 600;
  color: #92400e;
  background: #fef3c7;
  border-radius: 9999px;
}

.place-order-btn {
  padding: 0.5rem 1.25rem;
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 6px;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.notice {
  margin: 0 1.5rem 1rem;
  padding: 0.75rem 1rem;
  border-radius: 6px;
  font-size: 0.875rem;
}

.notice-success {
  background: #d1fae5;
  color: #065f46;
  border: 1px solid #a7f3d0;
}

.notice-success a {
  margin-left: 0.5rem;
  color: #065f46;
  font-weight: 600;
}

.notice-error {
  background: #fee2e2;
  color: #991b1b;
  border: 1px solid #fecaca;
}

.empty-state {
  padding: 2rem;
  text-align: center;
  color: #64748b;
}
</style>
