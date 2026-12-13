import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, type BillingEntity, type Warehouse } from './api'

export const useReferenceStore = defineStore('references', () => {
  const entities = ref<BillingEntity[]>([])
  const warehouses = ref<Warehouse[]>([])
  let loaded = false
  let pending: Promise<void> | undefined

  function load() {
    if (loaded) return Promise.resolve()
    if (!pending) {
      pending = Promise.all([api<BillingEntity[]>('/billing-entities'), api<Warehouse[]>('/warehouses')])
        .then(([companies, ledgers]) => {
          entities.value = companies
          warehouses.value = ledgers
          loaded = true
        })
        .finally(() => { pending = undefined })
    }
    return pending
  }

  return { entities, warehouses, load }
})
