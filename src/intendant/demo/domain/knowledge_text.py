"""Textes fixes, rédigés pour les évaluations du groupe fictif."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Topic:
    key: str
    kind: str
    theme: str
    title_fr: str
    text_fr: str
    title_de: str
    text_de: str

    def localized(self, language: str) -> tuple[str, str]:
        if language == "de":
            return self.title_de, self.text_de
        return self.title_fr, self.text_fr


TOPICS = (
    Topic(
        "badge",
        "procedure",
        "rh",
        "Remplacement d'un badge perdu",
        "Signalez la perte au {accueil}. Le badge de remplacement est remis dans un délai "
        "de {delai}, après vérification de votre identité.",
        "Ersatz für einen verlorenen Ausweis",
        "Melden Sie den Verlust bei der Stelle {accueil}. Nach Prüfung Ihrer Identität erhalten "
        "Sie innerhalb von {delai} einen Ersatzausweis.",
    ),
    Topic(
        "mfa",
        "politique",
        "it",
        "Protection des comptes",
        "L'authentification multifacteur est obligatoire sur les comptes de travail. "
        "Un code reçu pour une connexion inattendue doit être ignoré.",
        "Schutz von Benutzerkonten",
        "Für geschäftliche Konten ist die Mehrfaktor-Authentifizierung Pflicht. "
        "Bestätigen Sie keine unerwartete Anmeldeanfrage.",
    ),
    Topic(
        "vpn",
        "procedure",
        "it",
        "Connexion à distance",
        "Ouvrez le client VPN depuis le poste géré. Sélectionnez le profil professionnel, "
        "puis confirmez la connexion avec le second facteur.",
        "Fernzugriff",
        "Öffnen Sie den VPN-Client am verwalteten Gerät, wählen Sie das Firmenprofil und "
        "bestätigen Sie die Anmeldung mit dem zweiten Faktor.",
    ),
    Topic(
        "conges",
        "politique",
        "rh",
        "Planification des congés",
        "La demande de congé est déposée dans le portail RH dix jours ouvrés avant le départ. "
        "Le responsable confirme la couverture de l'activité avant approbation.",
        "Urlaubsplanung",
        "Der Urlaubsantrag wird zehn Arbeitstage vor dem Beginn im Personalportal gestellt. "
        "Die Führungskraft prüft vor der Genehmigung die Vertretung.",
    ),
    Topic(
        "mots-de-passe",
        "faq",
        "it",
        "Mot de passe oublié",
        "La page de connexion propose une réinitialisation en libre-service. Si le second "
        "facteur est inaccessible, contactez l'assistance depuis un canal connu.",
        "Passwort vergessen",
        "Auf der Anmeldeseite steht die Selbstbedienungsfunktion zur Verfügung. "
        "Wenn der zweite Faktor fehlt, wenden Sie sich über einen bekannten Kanal an den Support.",
    ),
    Topic(
        "attestation",
        "faq",
        "rh",
        "Attestation d'emploi",
        "L'attestation d'emploi est disponible dans la rubrique Mes documents du portail RH. "
        "Une correction de l'intitulé de poste est traitée par les ressources humaines.",
        "Beschäftigungsbescheinigung",
        "Die Bescheinigung steht im Personalportal unter Meine Dokumente bereit. "
        "Korrekturen der Stellenbezeichnung bearbeitet die Personalabteilung.",
    ),
    Topic(
        "atelier",
        "procedure",
        "it",
        "Accès au poste atelier",
        "Pour emprunter le poste de test, réservez un créneau auprès du référent de votre unité. "
        "Fermez votre session et restituez le matériel après l'essai.",
        "Zugang zum Werkstattrechner",
        "Buchen Sie beim technischen Ansprechpartner Ihrer Einheit einen Termin. "
        "Melden Sie sich nach dem Test ab und geben Sie das Gerät zurück.",
    ),
    Topic(
        "portable",
        "politique",
        "it",
        "Protection des portables",
        "Verrouillez votre session en quittant le poste. Les portables professionnels restent "
        "dans un espace fermé quand ils sont laissés sans surveillance.",
        "Schutz von Notebooks",
        "Sperren Sie den Bildschirm beim Verlassen des Arbeitsplatzes. "
        "Unbeaufsichtigte Firmennotebooks bleiben in einem verschlossenen Raum.",
    ),
    Topic(
        "arrivee",
        "procedure",
        "rh",
        "Accueil des nouvelles recrues",
        "Le référent d'accueil organise une visite du site le premier jour et présente "
        "les contacts IT et RH de l'unité.",
        "Einführung neuer Mitarbeitender",
        "Am ersten Arbeitstag organisiert die zuständige Person einen Rundgang und "
        "stellt die IT- und Personalkontakte der Einheit vor.",
    ),
)
