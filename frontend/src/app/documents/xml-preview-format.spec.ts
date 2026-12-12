import { decodeXml, previewXml } from './xml-preview-format';

describe('Mise en forme de l’aperçu XML', () => {
  it('conserve le texte mixte et les entités de la source', () => {
    const xml = '<p>avant <b>x &amp; y</b> après</p>';
    const tokens = previewXml(xml);
    expect(tokens.map((token) => token.text).join('')).toBe(xml);
    expect(tokens).toContainEqual({ text: '&amp;', tone: 'entity' });
  });

  it('affiche la déclaration DTD et son contenu littéralement', () => {
    const xml = '<!DOCTYPE r [<!ENTITY demo "essai">]><r>&demo;</r>';
    expect(
      previewXml(xml)
        .map((token) => token.text)
        .join(''),
    ).toBe(xml);
  });

  it('conserve les attributs et leurs guillemets dans les balises', () => {
    const xml = `<r id="42" data-x='a > b'/>`;
    const tokens = previewXml(xml);
    expect(tokens.map((token) => token.text).join('')).toBe(xml);
    expect(tokens).toContainEqual({ text: 'data-x', tone: 'attribute' });
    expect(tokens).toContainEqual({ text: "'a > b'", tone: 'value' });
  });

  it('respecte l’encodage indiqué dans la déclaration XML', () => {
    const declaration = '<?xml version="1.0" encoding="windows-1252"?>';
    const prefix = new TextEncoder().encode(declaration + '<r>');
    const bytes = Uint8Array.of(...prefix, 0xe9, ...new TextEncoder().encode('</r>')).buffer;
    expect(decodeXml(bytes)).toBe(declaration + '<r>é</r>');
  });

  it('lit un fichier XML UTF-16 avec marque d’ordre des octets', () => {
    const bytes = Uint8Array.of(0xff, 0xfe, 0x3c, 0, 0x72, 0, 0x2f, 0, 0x3e, 0).buffer;
    expect(decodeXml(bytes)).toBe('<r/>');
  });
});
