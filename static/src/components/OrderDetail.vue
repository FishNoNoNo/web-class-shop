<script setup>
import { orderStatusClass, orderStatusText, upstreamStatusText, isFinished } from "../lib/order";

defineProps({
  order: { type: Object, required: true },
});

const emit = defineEmits(["pay", "refresh"]);

const isUpstreamDone = (item) => isFinished(item);
</script>

<template>
  <div class="text-sm">
    <div class="mb-3 text-lg font-semibold" :class="orderStatusClass(order)">
      {{ orderStatusText(order) }}
    </div>
    <p v-if="order.message" class="muted">{{ order.message }}</p>

    <dl class="my-3.5 grid grid-cols-[88px_1fr] gap-x-3 gap-y-2.5">
      <dt class="text-muted">订单号</dt>
      <dd class="break-all">{{ order.order_id }}</dd>
      <dt class="text-muted">商品</dt>
      <dd class="break-all">{{ order.product_name }}</dd>
      <dt class="text-muted">学校</dt>
      <dd class="break-all">{{ order.school || "—" }}</dd>
      <dt class="text-muted">账号</dt>
      <dd class="break-all">{{ order.account }}</dd>
      <dt class="text-muted">金额</dt>
      <dd>￥{{ order.amount }}</dd>
    </dl>

    <div>
      <div class="muted">已选课程</div>
      <ul class="list-disc pl-4.5">
        <li v-for="(course, index) in order.courses || []" :key="index">
          {{ course.name }}
        </li>
      </ul>
    </div>

    <div v-if="(order.upstream_orders || []).length" class="mt-3.5 text-[13px]">
      <div class="muted mb-1.5">订单进度</div>
      <div
        v-for="(item, index) in order.upstream_orders"
        :key="item.id || index"
        class="mb-2 rounded-lg border border-line px-3 py-2.5"
      >
        <div class="flex flex-wrap items-center gap-x-1.5">
          <b class="font-semibold">#{{ item.id }}</b>
          <span
            v-if="item.status"
            class="rounded-full px-2 py-px text-xs"
            :class="isUpstreamDone(item) ? 'bg-green-50 text-green-700' : 'bg-brand-soft text-brand'"
          >
            {{ upstreamStatusText(item.status) }}
          </span>
        </div>
        <div v-if="item.kcname" class="muted">{{ item.kcname }}</div>
        <div v-if="item.process">{{ item.process }}</div>
        <div v-if="item.remarks" class="muted">备注：{{ item.remarks }}</div>
        <div v-if="item.addtime" class="muted">下单：{{ item.addtime }}</div>
      </div>
    </div>

    <div class="mt-4.5 flex flex-wrap gap-2.5">
      <template v-if="order.status === 'unpaid'">
        <button type="button" class="btn" @click="emit('pay', order)">去支付</button>
      </template>
      <button
        v-else-if="order.status !== 'failed'"
        type="button"
        class="btn btn-ghost"
        @click="emit('refresh', order)"
      >
        刷新进度
      </button>
    </div>
  </div>
</template>
