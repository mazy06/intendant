import { Component, ViewEncapsulation, computed, input } from '@angular/core';

export interface CertificateField {
  readonly label: string;
  readonly certificate: string;
  readonly policy: string;
}

/** Contrôle d'une attestation : chaque mention est confrontée à la police avant délivrance. */
@Component({
  selector: 'app-ui-certificate-check',
  host: { class: 'ui-workflow ui-metier' },
  styleUrls: ['../../workflow/workflow.scss', '../metiers.scss'],
  encapsulation: ViewEncapsulation.None,
  template: `
    <p class="metier-summary">
      <strong>{{ reference() }}</strong>
      <span
        role="status"
        class="ui-status"
        [class.ui-status-success]="!gaps()"
        [class.ui-status-error]="gaps()"
        >{{ verdict() }}</span
      >
    </p>
    <ul class="metier-list">
      @for (field of checks(); track field.label) {
        <li class="ui-panel metier-item">
          <strong>{{ field.label }}</strong>
          @if (field.certificate === field.policy) {
            <span class="ui-status ui-status-success">Conforme</span>
          } @else {
            <span class="ui-status ui-status-error">Écart</span>
          }
          <div class="metier-compare">
            <div>
              <small>Attestation</small>
              <span>{{ field.certificate }}</span>
            </div>
            <div>
              <small>Police</small>
              <span>{{ field.policy }}</span>
            </div>
          </div>
        </li>
      }
    </ul>
  `,
})
export class UiCertificateCheck {
  readonly reference = input.required<string>();
  readonly checks = input.required<readonly CertificateField[]>();

  protected readonly gaps = computed(
    () => this.checks().filter((field) => field.certificate !== field.policy).length,
  );
  protected readonly verdict = computed(() => {
    const gaps = this.gaps();
    if (!gaps) return 'Délivrable';
    return `À corriger · ${gaps} écart${gaps > 1 ? 's' : ''}`;
  });
}
