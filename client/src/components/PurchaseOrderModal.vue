<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div
          class="modal-container"
          role="dialog"
          aria-modal="true"
          aria-labelledby="po-modal-title"
          @click.stop
        >
          <div class="modal-header">
            <h3 id="po-modal-title" class="modal-title">
              {{ mode === 'view' ? t('purchaseOrder.viewTitle') : t('purchaseOrder.createTitle') }}
            </h3>
            <button type="button" class="close-button" :aria-label="t('common.close')" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <!-- Create mode -->
          <form v-if="mode === 'create'" class="po-form" novalidate @submit.prevent="submit">
            <div class="modal-body">
              <div class="item-summary">
                <div class="info-label">{{ t('purchaseOrder.backlogItem') }}</div>
                <div class="summary-name">{{ translateProductName(backlogItem.item_name) }}</div>
                <div class="summary-meta">
                  <span class="mono">{{ backlogItem.order_id }}</span>
                  <span class="mono">{{ backlogItem.item_sku }}</span>
                  <span class="shortage-text">{{ t('purchaseOrder.shortage', { units: shortage }) }}</span>
                </div>
              </div>

              <div class="form-grid">
                <div class="form-group full">
                  <label for="po-supplier">{{ t('purchaseOrder.supplier') }}</label>
                  <input
                    id="po-supplier"
                    v-model="form.supplier"
                    type="text"
                    class="po-input"
                    maxlength="200"
                    required
                    autocomplete="off"
                    :placeholder="t('purchaseOrder.supplierPlaceholder')"
                  />
                </div>

                <div class="form-group">
                  <label for="po-quantity">{{ t('purchaseOrder.quantity') }}</label>
                  <input
                    id="po-quantity"
                    v-model="form.quantity"
                    type="number"
                    class="po-input"
                    min="1"
                    max="1000000"
                    step="1"
                    required
                  />
                </div>

                <div class="form-group">
                  <label for="po-unit-cost">{{ t('purchaseOrder.unitCost') }}</label>
                  <input
                    id="po-unit-cost"
                    v-model="form.unitCost"
                    type="number"
                    class="po-input"
                    min="0.01"
                    max="1000000"
                    step="0.01"
                    required
                  />
                </div>

                <div class="form-group">
                  <label for="po-delivery">{{ t('purchaseOrder.expectedDelivery') }}</label>
                  <input
                    id="po-delivery"
                    v-model="form.deliveryDate"
                    type="date"
                    class="po-input"
                    :min="todayString"
                    required
                  />
                </div>

                <div class="form-group">
                  <label for="po-total">{{ t('purchaseOrder.totalCost') }}</label>
                  <output id="po-total" class="total-value" for="po-quantity po-unit-cost">{{ formatMoney(totalCost) }}</output>
                </div>

                <div class="form-group full">
                  <label for="po-notes">{{ t('purchaseOrder.notes') }}</label>
                  <textarea
                    id="po-notes"
                    v-model="form.notes"
                    class="po-input"
                    rows="3"
                    maxlength="1000"
                    :placeholder="t('purchaseOrder.notesPlaceholder')"
                  ></textarea>
                </div>
              </div>

              <div v-if="submitError" class="error-message" role="alert">{{ submitError }}</div>
            </div>

            <div class="modal-footer">
              <button type="button" class="btn-secondary" @click="close">{{ t('common.cancel') }}</button>
              <button type="submit" class="btn-primary" :disabled="!isFormValid || submitting">
                {{ submitting ? t('purchaseOrder.submitting') : t('purchaseOrder.submit') }}
              </button>
            </div>
          </form>

          <!-- View mode -->
          <template v-else>
            <div class="modal-body">
              <div v-if="loading" class="state-message">{{ t('purchaseOrder.loading') }}</div>
              <div v-else-if="loadError" class="error-message" role="alert">{{ loadError }}</div>
              <div v-else-if="purchaseOrder" class="info-grid">
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.poNumber') }}</div>
                  <div class="info-value mono">{{ purchaseOrder.id }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.status') }}</div>
                  <div class="info-value">
                    <span class="badge">{{ statusLabel }}</span>
                  </div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.supplier') }}</div>
                  <div class="info-value">{{ purchaseOrder.supplier_name }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.quantity') }}</div>
                  <div class="info-value">{{ purchaseOrder.quantity }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.unitCost') }}</div>
                  <div class="info-value">{{ formatMoney(purchaseOrder.unit_cost) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.totalCost') }}</div>
                  <div class="info-value">{{ formatMoney(purchaseOrder.quantity * purchaseOrder.unit_cost) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.expectedDelivery') }}</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.expected_delivery_date) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.createdDate') }}</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.created_date) }}</div>
                </div>
                <div v-if="purchaseOrder.notes" class="info-item full">
                  <div class="info-label">{{ t('purchaseOrder.notes') }}</div>
                  <div class="info-value notes">{{ purchaseOrder.notes }}</div>
                </div>
              </div>
            </div>

            <div class="modal-footer">
              <button type="button" class="btn-secondary" @click="close">{{ t('common.close') }}</button>
            </div>
          </template>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { useI18n } from '../composables/useI18n'
import { api } from '../api'
import { formatCurrencyWithDecimals } from '../utils/currency'

const MAX_VALUE = 1000000

const pad = (n) => String(n).padStart(2, '0')

// Local-time YYYY-MM-DD, offset by a number of days
const localDateString = (offsetDays = 0) => {
  const d = new Date()
  const shifted = new Date(d.getFullYear(), d.getMonth(), d.getDate() + offsetDays)
  return `${shifted.getFullYear()}-${pad(shifted.getMonth() + 1)}-${pad(shifted.getDate())}`
}

export default {
  name: 'PurchaseOrderModal',
  props: {
    isOpen: {
      type: Boolean,
      default: false
    },
    backlogItem: {
      type: Object,
      default: null
    },
    mode: {
      type: String,
      default: 'create',
      validator: (value) => ['create', 'view'].includes(value)
    }
  },
  emits: ['close', 'po-created'],
  setup(props, { emit }) {
    const { t, currentLocale, currentCurrency, translateProductName } = useI18n()

    const form = ref({ supplier: '', quantity: '', unitCost: '', deliveryDate: '', notes: '' })
    const todayString = ref(localDateString(0))
    const submitting = ref(false)
    const submitError = ref('')

    const purchaseOrder = ref(null)
    const loading = ref(false)
    const loadError = ref('')
    let loadToken = 0

    const shortage = computed(() => {
      if (!props.backlogItem) return 0
      return Math.max(0, (props.backlogItem.quantity_needed || 0) - (props.backlogItem.quantity_available || 0))
    })

    const parsedQuantity = computed(() => {
      const raw = form.value.quantity
      if (raw === '' || raw === null || raw === undefined) return NaN
      return Number(raw)
    })

    const parsedUnitCost = computed(() => {
      const raw = form.value.unitCost
      if (raw === '' || raw === null || raw === undefined) return NaN
      return Number(raw)
    })

    const isDateValid = computed(() => {
      const value = form.value.deliveryDate
      if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
      if (isNaN(new Date(value).getTime())) return false
      return value >= todayString.value
    })

    const isFormValid = computed(() => {
      const q = parsedQuantity.value
      const c = parsedUnitCost.value
      return (
        form.value.supplier.trim().length > 0 &&
        Number.isInteger(q) && q >= 1 && q <= MAX_VALUE &&
        Number.isFinite(c) && c > 0 && c <= MAX_VALUE &&
        isDateValid.value
      )
    })

    const totalCost = computed(() => {
      const q = parsedQuantity.value
      const c = parsedUnitCost.value
      if (!Number.isFinite(q) || !Number.isFinite(c) || q <= 0 || c <= 0) return 0
      return q * c
    })

    const statusLabel = computed(() => {
      const raw = purchaseOrder.value?.status
      if (!raw) return '-'
      const key = `purchaseOrder.statuses.${String(raw).toLowerCase()}`
      const translated = t(key)
      return translated === key ? raw : translated
    })

    // Input is always USD; display converts to JPY in Japanese
    const formatMoney = (amount) => {
      const n = Number(amount)
      if (!Number.isFinite(n)) return '-'
      return formatCurrencyWithDecimals(n, currentCurrency.value, 2)
    }

    // Date-only strings are parsed as UTC, so format in UTC
    const formatDate = (value) => {
      if (!value) return '-'
      const d = new Date(value)
      if (isNaN(d.getTime())) return '-'
      return d.toLocaleDateString(currentLocale.value === 'ja' ? 'ja-JP' : 'en-US', {
        year: 'numeric', month: 'short', day: 'numeric',
        timeZone: typeof value === 'string' && value.length === 10 ? 'UTC' : undefined
      })
    }

    const resetForm = () => {
      todayString.value = localDateString(0)
      form.value = {
        supplier: '',
        quantity: shortage.value > 0 ? String(shortage.value) : '1',
        unitCost: '',
        deliveryDate: localDateString(14),
        notes: ''
      }
      submitting.value = false
      submitError.value = ''
    }

    const loadPurchaseOrder = async () => {
      const token = ++loadToken
      purchaseOrder.value = null
      loadError.value = ''
      loading.value = true
      try {
        const result = await api.getPurchaseOrderByBacklogItem(props.backlogItem.id)
        if (token !== loadToken) return
        purchaseOrder.value = result
      } catch (err) {
        if (token !== loadToken) return
        loadError.value = t('purchaseOrder.loadFailed')
        console.error('Failed to load purchase order:', err)
      } finally {
        if (token === loadToken) loading.value = false
      }
    }

    const submit = async () => {
      if (submitting.value || !isFormValid.value || !props.backlogItem) return
      submitting.value = true
      submitError.value = ''
      const itemId = props.backlogItem.id
      try {
        const created = await api.createPurchaseOrder({
          backlog_item_id: itemId,
          supplier_name: form.value.supplier.trim(),
          quantity: parsedQuantity.value,
          unit_cost: parsedUnitCost.value,
          expected_delivery_date: form.value.deliveryDate,
          notes: form.value.notes.trim()
        })
        submitting.value = false
        emit('po-created', created)
      } catch (err) {
        const detail = err?.response?.data?.detail
        submitError.value = typeof detail === 'string' && detail ? detail : t('purchaseOrder.createFailed')
        console.error('Failed to create purchase order:', err)
        submitting.value = false
      }
    }

    const close = () => {
      emit('close')
    }

    const onKeydown = (event) => {
      if (event.key === 'Escape') close()
    }

    // (Re)initialise whenever the modal opens or the item/mode changes
    watch(
      () => [props.isOpen, props.backlogItem?.id, props.mode],
      ([open, id, mode]) => {
        if (open && id !== undefined) {
          if (mode === 'view') {
            loadPurchaseOrder()
          } else {
            loadToken++
            loading.value = false
            purchaseOrder.value = null
            resetForm()
          }
        } else if (!open) {
          loadToken++
          loading.value = false
        }
      },
      { immediate: true }
    )

    watch(
      () => props.isOpen,
      (open) => {
        if (open) document.addEventListener('keydown', onKeydown)
        else document.removeEventListener('keydown', onKeydown)
      },
      { immediate: true }
    )

    onBeforeUnmount(() => {
      document.removeEventListener('keydown', onKeydown)
    })

    return {
      t,
      translateProductName,
      form,
      todayString,
      submitting,
      submitError,
      purchaseOrder,
      loading,
      loadError,
      shortage,
      isFormValid,
      totalCost,
      statusLabel,
      formatMoney,
      formatDate,
      submit,
      close
    }
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 640px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.po-form {
  display: flex;
  flex-direction: column;
  min-height: 0;
  flex: 1;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
  margin: 0;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  transition: all 0.15s ease;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 2rem;
}

.item-summary {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 1rem 1.25rem;
  margin-bottom: 1.5rem;
}

.summary-name {
  font-size: 1.125rem;
  font-weight: 700;
  color: #0f172a;
  margin: 0.375rem 0;
}

.summary-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1.25rem;
  font-size: 0.875rem;
  color: #64748b;
}

.shortage-text {
  color: #dc2626;
  font-weight: 600;
}

.mono {
  font-family: 'Monaco', 'Courier New', monospace;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.25rem;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  min-width: 0;
}

.form-group.full,
.info-item.full {
  grid-column: 1 / -1;
}

label,
.info-label {
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.po-input {
  padding: 0.625rem 0.75rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.938rem;
  color: #0f172a;
  font-family: inherit;
  background: white;
  transition: border-color 0.15s ease;
  width: 100%;
  box-sizing: border-box;
}

.po-input:focus {
  outline: none;
  border-color: #64748b;
}

textarea.po-input {
  resize: vertical;
}

.total-value {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  padding: 0.375rem 0;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.5rem;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  min-width: 0;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
  overflow-wrap: anywhere;
}

.info-value.notes {
  white-space: pre-wrap;
}

.badge {
  display: inline-block;
  padding: 0.25rem 0.625rem;
  border-radius: 4px;
  font-size: 0.75rem;
  font-weight: 600;
  background: #fed7aa;
  color: #92400e;
}

.state-message {
  text-align: center;
  padding: 2rem;
  color: #64748b;
}

.error-message {
  margin-top: 1rem;
  padding: 0.75rem 1rem;
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 8px;
  color: #991b1b;
  font-size: 0.875rem;
}

.modal-footer {
  padding: 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary,
.btn-primary {
  padding: 0.625rem 1.25rem;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-secondary {
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  color: #334155;
}

.btn-secondary:hover {
  background: #e2e8f0;
  border-color: #cbd5e1;
}

.btn-primary {
  background: #0f172a;
  border: 1px solid #0f172a;
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: #1e293b;
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

@media (max-width: 520px) {
  .form-grid,
  .info-grid {
    grid-template-columns: 1fr;
  }
}

/* Modal transition animations */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-active .modal-container,
.modal-leave-active .modal-container {
  transition: transform 0.2s ease;
}

.modal-enter-from .modal-container,
.modal-leave-to .modal-container {
  transform: scale(0.95);
}
</style>
