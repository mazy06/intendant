import { Component, input, model } from '@angular/core';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';

@Component({
  selector: 'app-ui-search-field',
  imports: [MatFormFieldModule, MatInputModule],
  templateUrl: './search-field.html',
  styleUrl: './search-field.scss',
  host: { class: 'ui-field' },
})
export class UiSearchField {
  readonly fieldId = input.required<string>();
  readonly label = input.required<string>();
  readonly value = model('');
  readonly maxLength = input<number>();
  readonly disabled = input(false);

  protected clear(search: HTMLInputElement): void {
    this.value.set('');
    search.focus();
  }
}
