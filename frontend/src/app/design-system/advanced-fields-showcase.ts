import { Component, computed, signal } from '@angular/core';
import { MatAutocompleteModule } from '@angular/material/autocomplete';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';

@Component({
  selector: 'app-advanced-fields-showcase',
  imports: [MatAutocompleteModule, MatFormFieldModule, MatInputModule, MatSlideToggleModule],
  templateUrl: './advanced-fields-showcase.html',
  styleUrl: './advanced-fields-showcase.scss',
})
export class AdvancedFieldsShowcase {
  protected readonly supplier = signal('');
  protected readonly suppliers = computed(() => {
    const query = this.supplier().trim().toLocaleLowerCase('fr');
    return ['Atelier Méridien', 'Coursiers du Parc', 'Papeterie du Canal'].filter((name) =>
      name.toLocaleLowerCase('fr').includes(query),
    );
  });
}
