import { Component, computed, input } from '@angular/core';

import { ReplayOnHover } from '../motion/replay-on-hover';

export interface ForecastSeries {
  readonly actual: readonly number[];
  readonly forecast: readonly number[];
  readonly threshold: number;
  readonly forceMax?: number;
}

const LEFT = 38;
const RIGHT = 548;
const TOP = 12;
const BASELINE = 148;

@Component({
  selector: 'app-ui-forecast-chart',
  hostDirectives: [ReplayOnHover],
  template: `
    @for (chart of [plot()]; track chart) {
      <svg viewBox="0 0 560 160" aria-hidden="true">
        @for (tick of chart.ticks; track tick.value) {
          <path class="grid-line" [attr.d]="'M 38,' + tick.y + ' H 548'" />
          <text x="29" [attr.y]="tick.y + 4" text-anchor="end">{{ tick.value }}</text>
        }
        <polygon [attr.points]="chart.area" class="area" />
        <path class="threshold" [attr.d]="'M 38,' + chart.threshold + ' H 548'" />
        <path class="pivot" [attr.d]="'M ' + chart.nowX + ',12 V148'" />
        <polyline class="actual" pathLength="1" [attr.points]="chart.actual" />
        <polyline class="forecast" [attr.points]="chart.forecast" />
        <circle class="now" [attr.cx]="chart.nowX" [attr.cy]="chart.nowY" r="3.5" />
        <circle class="end" cx="548" [attr.cy]="chart.endY" r="3.5" [class.risk]="risk()" />
      </svg>
    }
    <div class="legend" aria-live="polite">
      <span
        ><i class="legend-sample observed"></i> Observé <b>{{ now() }}</b></span
      >
      <span
        ><i class="legend-sample projection"></i> Prévu <b>{{ future() }}</b></span
      >
      <span
        ><i class="legend-sample limit"></i> {{ thresholdLabel() }}
        <b>{{ series().threshold }}</b></span
      >
    </div>
    <div class="chart-status" aria-live="polite">
      @if (risk()) {
        <span class="ui-status ui-status-warning">{{ riskLabel() }}</span>
      }
    </div>
  `,
  styleUrl: './forecast-chart.scss',
})
export class UiForecastChart {
  readonly series = input.required<ForecastSeries>();
  readonly thresholdLabel = input.required<string>();
  readonly direction = input<'below' | 'above'>('below');
  readonly riskLabel = input.required<string>();

  protected readonly now = computed(() => this.series().actual.at(-1) ?? 0);
  protected readonly future = computed(() => this.series().forecast.at(-1) ?? this.now());
  protected readonly risk = computed(() =>
    this.direction() === 'below'
      ? this.future() < this.series().threshold
      : this.future() > this.series().threshold,
  );

  protected readonly plot = computed(() => {
    const { actual, forecast, threshold, forceMax } = this.series();
    const maximum = Math.max(2, threshold, ...actual, ...forecast, forceMax ?? 0);
    const topTick = Math.ceil(maximum / 2) * 2;
    const dx = (RIGHT - LEFT) / Math.max(1, actual.length + forecast.length - 1);
    const x = (index: number) => LEFT + index * dx;
    const y = (value: number) => BASELINE - (value / topTick) * (BASELINE - TOP);
    const nowX = x(Math.max(0, actual.length - 1));
    const nowY = y(this.now());
    const measured = actual.map((value, index) => `${x(index)},${y(value)}`).join(' ');
    const projected = forecast.map((value, index) => `${x(actual.length + index)},${y(value)}`);
    return {
      ticks: [0, topTick / 2, topTick].map((value) => ({ value, y: y(value) })),
      threshold: y(threshold),
      nowX,
      nowY,
      endY: y(this.future()),
      actual: measured,
      area: `${LEFT},${BASELINE} ${measured} ${nowX},${BASELINE}`,
      forecast: [`${nowX},${nowY}`, ...projected].join(' '),
    };
  });
}
