# 🎨 PROMPT POUR KIMI - Génération Présentation PowerPoint

## 📋 INSTRUCTIONS POUR KIMI

Crée une présentation PowerPoint professionnelle de **20 slides** pour une soutenance de licence sur le projet **ROBOT-GYM : Coach Fitness Intelligent Autonome**.

---

## 🎨 STYLE VISUEL REQUIS

### Palette de Couleurs Professionnelle

**Couleurs Principales :**
- **Bleu Foncé** (#2C3E50) : Titres, headers, texte important
- **Bleu Ciel** (#3498DB) : Accents, boutons, éléments interactifs
- **Vert Succès** (#27AE60) : Résultats positifs, checkmarks, succès
- **Orange Attention** (#E67E22) : Limitations, points d'attention
- **Gris Foncé** (#34495E) : Texte secondaire
- **Blanc** (#FFFFFF) : Background principal
- **Gris Clair** (#ECF0F1) : Background secondaire, zones de texte

### Design Guidelines

**Layout :**
- Fond blanc ou gris très clair
- Headers avec bande colorée (bleu foncé)
- Marges généreuses (minimum 2cm)
- Police sans-serif moderne (Segoe UI, Arial, Calibri)
- Taille titre : 40-44pt (gras)
- Taille sous-titre : 28-32pt
- Taille texte : 20-24pt
- Icônes et pictogrammes pour illustrer concepts

**Hiérarchie Visuelle :**
- Numéro de slide en haut à droite (petit, discret)
- Titre centré ou aligné gauche avec ligne de séparation
- Contenu organisé en colonnes ou blocs
- Points clés avec bullet points colorés
- Citations/stats importantes en GRAND et coloré

---

## 📊 CONTENU DES 20 SLIDES

### SLIDE 1 : Page de Titre
**Background :** Dégradé bleu foncé → bleu ciel

**Contenu :**
- Titre principal (blanc, 48pt, gras) : **🤖 ROBOT-GYM**
- Sous-titre (blanc, 32pt) : Coach Fitness Intelligent Autonome
- Description (blanc, 24pt) : Système Embarqué avec Vision par Ordinateur et IA
- En bas :
  - Étudiant : [Nom] (blanc, 20pt)
  - Formation : Licence [Spécialité]
  - Date : 14 Mai 2026
  - Encadrant : [Nom]
- **Image :** Photo du système assemblé (si disponible) ou icône robot/fitness

**Design :** Moderne, épuré, professionnel

---

### SLIDE 2 : Problématique
**Background :** Blanc

**Header :** Bande bleu foncé avec texte blanc "PROBLÉMATIQUE"

**Layout :** 2 colonnes

**Colonne Gauche - Problèmes Actuels (icônes rouges ❌) :**
- 🏋️ Coachs personnels : **50-100€/heure**
- ⚠️ Risque de blessures (mauvaise posture)
- 📉 Manque de motivation
- 📊 Pas d'historique détaillé

**Colonne Droite - Notre Solution (icônes vertes ✅) :**
- 📹 Vision par ordinateur temps réel
- 🤖 IA pour détection mouvements
- 🔊 Feedback vocal instantané
- 📱 Dashboard web interactif
- 💰 Budget : **360€ seulement**

**Visuel :** Encadré en bas avec chiffre clé en GRAND :
```
┌────────────────────────────┐
│  360€ vs 1500€ (Mirror)   │
│   ROI en 4-7 séances !    │
└────────────────────────────┘
```
(Police 36pt, vert, gras)

---

### SLIDE 3 : Objectifs du Projet
**Background :** Blanc avec zone grise claire pour les objectifs

**Header :** "OBJECTIFS DU PROJET"

**Layout :** 6 cartes avec icônes

```
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│ 🎯 Objectif 1   │  │ 🎯 Objectif 2   │  │ 🎯 Objectif 3   │
│ Détection auto  │  │ Analyse angles  │  │ Comptage reps   │
│ de personne     │  │ temps réel      │  │ automatique     │
└─────────────────┘  └─────────────────┘  └─────────────────┘

┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│ 🎯 Objectif 4   │  │ 🎯 Objectif 5   │  │ 🎯 Objectif 6   │
│ Coaching vocal  │  │ Historique      │  │ Système         │
│ intelligent     │  │ détaillé        │  │ autonome        │
└─────────────────┘  └─────────────────┘  └─────────────────┘
```

**Chaque carte :**
- Background gris clair (#ECF0F1)
- Bordure bleu ciel gauche (5px)
- Icône en haut (colorée, 48px)
- Texte centré (20pt)

---

### SLIDE 4 : Contexte - État de l'Art
**Background :** Blanc

**Header :** "ÉTAT DE L'ART"

**Timeline Visuelle (haut de slide) :**
```
2010-2015        2015-2020        2020-2025        2025+
   ●──────────────●──────────────●──────────────●
Montres        Apps mobiles   IA + Vision    ROBOT-GYM
connectées     coaching       biomécanique   (Notre projet)
```

**Tableau Comparatif (bas de slide) :**

| Solution | ✅ Avantages | ❌ Inconvénients | 💰 Prix |
|----------|-------------|------------------|---------|
| **Coach personnel** | Expertise humaine | Très coûteux | 50-100€/h |
| **Apps mobiles** | Accessibles | Pas d'analyse 3D | 10€/mois |
| **Mirror Fitness** | Écran interactif | Très cher | 1500€ |
| **🤖 ROBOT-GYM** | ✅ IA + Économique | Prototype | **360€** |

**Dernière ligne en surbrillance verte**

---

### SLIDE 5 : Architecture Matérielle
**Background :** Blanc

**Header :** "ARCHITECTURE MATÉRIELLE"

**Schéma Central (grand, coloré) :**
```
         ┌──────────────────────────────────┐
         │     JETSON NANO 4GB              │
         │     (Cerveau du système)         │
         └───────────┬──────────────────────┘
                     │
      ┌──────────────┼──────────────┐
      │              │              │
┌─────▼────┐   ┌────▼─────┐   ┌───▼────┐
│ OAK-D    │   │ HDMI     │   │ PCA9685│
│ Camera   │   │ Screen   │   │ (I2C)  │
│ USB 3.0  │   │ 480x320  │   │        │
└──────────┘   └──────────┘   └───┬────┘
                                  │
                             ┌────▼────┐
                             │ Servo   │
                             │ SG-5010 │
                             └─────────┘
```

**Utiliser des rectangles avec icônes pour chaque composant**

**Encadré Budget (coin bas droit, fond vert clair) :**
```
┌─────────────────────┐
│  COÛT TOTAL         │
│  360€               │
│  (~100€ Jetson)     │
│  (~150€ Caméra)     │
└─────────────────────┘
```

---

### SLIDE 6 : Composants Clés
**Background :** Blanc

**Header :** "COMPOSANTS PRINCIPAUX"

**Layout :** 3 colonnes avec cartes

**Colonne 1 - Jetson Nano :**
```
┌────────────────────────┐
│  [Icône/Image Jetson]  │
│  JETSON NANO 4GB       │
│  ─────────────────     │
│  • GPU 128-core CUDA   │
│  • RAM 4GB LPDDR4      │
│  • ARM A57 quad-core   │
│  Prix: 100€            │
└────────────────────────┘
```

**Colonne 2 - Caméra :**
```
┌────────────────────────┐
│  [Icône/Image Camera]  │
│  OAK-D LITE            │
│  ─────────────────     │
│  • 4MP RGB sensor      │
│  • USB 3.0             │
│  • 15 FPS @ 320x240    │
│  Prix: 150€            │
└────────────────────────┘
```

**Colonne 3 - Servo :**
```
┌────────────────────────┐
│  [Icône/Image Servo]   │
│  SERVO SG-5010         │
│  ─────────────────     │
│  • 180° rotation       │
│  • 5.5 kg/cm couple    │
│  • Tracking personne   │
│  Prix: 10€             │
└────────────────────────┘
```

**Chaque carte avec bordure colorée et ombre légère**

---

### SLIDE 7 : Architecture Logicielle
**Background :** Blanc

**Header :** "ARCHITECTURE LOGICIELLE"

**Diagramme en Couches (style moderne) :**

```
┌─────────────────────────────────────────────┐
│  PRÉSENTATION                               │
│  [Web Dashboard] [HDMI Display] [LCD I2C]  │
└─────────────────────────────────────────────┘
                    ▲
                    │
┌─────────────────────────────────────────────┐
│  MÉTIER                                     │
│  [Coaching] [Person Tracker] [Biomechanics]│
└─────────────────────────────────────────────┘
                    ▲
                    │
┌─────────────────────────────────────────────┐
│  PERCEPTION                                 │
│  [Pose Estimator] [Camera] [Session Track] │
└─────────────────────────────────────────────┘
                    ▲
                    │
┌─────────────────────────────────────────────┐
│  MATÉRIEL                                   │
│  [Servo PWM] [TTS] [Audio] [I2C Bus]       │
└─────────────────────────────────────────────┘
```

**Chaque couche avec couleur différente :**
- Présentation : Bleu ciel (#3498DB)
- Métier : Vert (#27AE60)
- Perception : Orange (#E67E22)
- Matériel : Gris (#7F8C8D)

**Flèches entre couches en pointillés**

---

### SLIDE 8 : Pipeline de Traitement
**Background :** Blanc

**Header :** "PIPELINE IA - TEMPS RÉEL"

**Flux horizontal avec temps :**

```
📹          🤖           📐           🔊
Camera  →  YOLOv8   →  Biomech  →  Coaching
 8ms      52ms        3ms         15ms
         
         [Skeleton]  [Angles]    [TTS]
                          │
                          ▼
                    🎯 Tracking
                       Servo
                      (2 sec)
```

**Design :**
- Grandes icônes colorées (64px)
- Temps en rouge sous chaque étape
- Flèches épaisses bleues
- Box final avec timing total

**Encadré résultat (fond vert clair) :**
```
┌──────────────────────────────┐
│  LATENCE TOTALE : 200ms      │
│  Objectif < 500ms ✅         │
└──────────────────────────────┘
```

---

### SLIDE 9 : Détection de Pose YOLOv8
**Background :** Blanc

**Header :** "DÉTECTION DE POSE - YOLOv8"

**Layout :** 2 parties

**Gauche - Image/Schéma Squelette :**
- Schéma des 17 keypoints COCO
- Corps humain avec points numérotés
- Couleurs différentes par partie (tête, bras, jambes)

**Droite - Spécifications :**

**Performance :**
```
┌────────────────────────┐
│ ⚡ 52ms/frame          │
│ 🎯 15 FPS stable       │
│ 📊 91% précision       │
│ 🔢 17 keypoints COCO   │
└────────────────────────┘
```

**Optimisations :**
- ✅ Résolution 224×224
- ✅ GPU CUDA activé
- ✅ FP16 inference
- ✅ Modèle nano (léger)

**Fond gris clair pour les encadrés**

---

### SLIDE 10 : Analyse Biomécanique
**Background :** Blanc

**Header :** "ANALYSE BIOMÉCANIQUE"

**Layout :** 2 colonnes

**Colonne 1 - Squat :**
```
SQUAT
─────────────────────
TOP (155°+)
    │
    ▼
DESCENDING
    │
    ▼
BOTTOM (<110°)
    │
    ▼
ASCENDING
    │
    ▼
TOP → +1 REP ✅
```

**Colonne 2 - Erreurs Détectées :**

**Erreurs Squat :**
- ❌ Genoux rentrés (>15° diff)
- ❌ Profondeur insuffisante
- ❌ Dos courbé (<150°)
- ❌ Asymétrie (>20° diff)

**Taux de détection :**
```
┌────────────────┐
│  87%           │
│  précision     │
└────────────────┘
```
(Grand, vert, gras)

**Diagramme avec flèches colorées pour le cycle**

---

### SLIDE 11 : Coaching Intelligent
**Background :** Blanc

**Header :** "COACHING INTELLIGENT"

**Layout :** Exemples de messages avec bulles de dialogue

**Exemples Contextuels :**

```
💬 "Only 108° — go deeper, hit parallel!"
   (Utilise angles réels du système)

💬 "Knees caving in! Push them out!"
   (Détection erreur posturale)

💬 "10 reps! Great work!"
   (Encouragement automatique)
```

**Système Anti-Spam :**

```
┌──────────────────────────────────┐
│  ⏱️ Cooldown 25s (même erreur)  │
│  ⏱️ Cooldown 40s (encouragements)│
│  ✅ Messages uniques jalons      │
└──────────────────────────────────┘
```

**Encouragements Temporels :**
- 0-5 min : "Good start!"
- 5-20 min : "Stay strong!"
- 20+ min : "Final push!"

**Design avec icônes parleur 🔊**

---

### SLIDE 12 : Dashboard Web
**Background :** Blanc

**Header :** "INTERFACE WEB DASHBOARD"

**Screenshot ou Mockup du Dashboard :**

```
┌─────────────────────────────────────────┐
│  FITNESS COACH  [Lock] [Reset] [Squat▼]│
├──────────────┬──────────────────────────┤
│  [VIDEO      │  REPS: 12                │
│   STREAM]    │  Phase: ASCENDING        │
│              │  Errors:                 │
│              │  ❌ Knees inward         │
│              │  Session: 05:32          │
│              │  FPS: 15                 │
├──────────────┴──────────────────────────┤
│  [History] [Analysis] [Settings]       │
└─────────────────────────────────────────┘
```

**Fonctionnalités (liste à puces) :**
- 📹 Stream vidéo MJPEG temps réel
- 📊 Compteur reps géant
- ⚠️ Erreurs en cours
- 📱 Responsive mobile
- 📈 Graphiques progression

**Technologies : Flask + SSE**

---

### SLIDE 13 : Défis Techniques Résolus
**Background :** Blanc

**Header :** "DÉFIS TECHNIQUES"

**Format : Problème → Solution (4 cartes) :**

**Carte 1 :**
```
┌────────────────────────────┐
│ ❌ TLS Memory Error        │
│ "cannot allocate memory"   │
│                            │
│ ✅ Nettoyage environnement │
│ LD_PRELOAD = ''            │
└────────────────────────────┘
```

**Carte 2 :**
```
┌────────────────────────────┐
│ ❌ YOLOv8 @ 640×640 = 5FPS│
│ Trop lent pour temps réel  │
│                            │
│ ✅ Résolution 224×224      │
│ + FP16 → 15 FPS ✅        │
└────────────────────────────┘
```

**Carte 3 :**
```
┌────────────────────────────┐
│ ❌ Spam vocal coaching     │
│ Message toutes les frames  │
│                            │
│ ✅ Cooldown 25 secondes    │
│ Anti-répétition ✅        │
└────────────────────────────┘
```

**Carte 4 :**
```
┌────────────────────────────┐
│ ❌ Servo jitter (vibration)│
│ Update trop fréquent       │
│                            │
│ ✅ Update toutes les 2s    │
│ Mouvement fluide ✅       │
└────────────────────────────┘
```

**Chaque carte : fond gris clair, bordure rouge (problème) puis verte (solution)**

---

### SLIDE 14 : Tests - Résultats Quantitatifs
**Background :** Blanc

**Header :** "RÉSULTATS DE TESTS"

**Layout :** Grands chiffres + graphiques

**Métriques Clés (grandes cartes colorées) :**

```
┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
│   98%    │  │  15 FPS  │  │  200ms   │  │  100%    │
│ Précision│  │ Temps réel│  │ Latence  │  │ Uptime   │
│ Comptage │  │  stable  │  │ feedback │  │ 30 min   │
└──────────┘  └──────────┘  └──────────┘  └──────────┘
```

**Chaque carte :**
- Chiffre en 64pt, gras, couleur
- Label en dessous (20pt, gris)
- Fond vert clair
- Icône en haut

**Graphique Barres (bas de slide) :**
- Objectif vs Atteint
- Barres vertes pour "Atteint"
- Ligne pointillée rouge pour "Objectif"

---

### SLIDE 15 : Tests Utilisateurs (N=10)
**Background :** Blanc

**Header :** "VALIDATION UTILISATEUR"

**Profils Testés :**
- 👤 5 Débutants fitness
- 👤 5 Pratiquants réguliers

**Graphique Radar/Étoile (centre) :**

```
      Facilité (4.5)
           ▲
           │
Qualité ◄──┼──► Utilité (4.3)
(3.7)      │
           │
      Précision (4.1)
```

**Résultats (tableau) :**

| Critère | Score | ⭐ |
|---------|-------|---|
| Facilité utilisation | 4.5 | ⭐⭐⭐⭐⭐ |
| Utilité feedback | 4.3 | ⭐⭐⭐⭐ |
| Précision détectée | 4.1 | ⭐⭐⭐⭐ |
| Interface web | 4.5 | ⭐⭐⭐⭐⭐ |
| **MOYENNE** | **4.2** | ⭐⭐⭐⭐ |

**Retours Qualitatifs (bulles) :**
- ✅ "Comptage automatique génial !"
- ✅ "Corrections vocales utiles"
- ⚠️ "Tracking se perd parfois"

---

### SLIDE 16 : Benchmark Performance
**Background :** Blanc

**Header :** "BENCHMARK RÉSOLUTIONS"

**Graphique Ligne Double :**

**Axe X :** Résolution (640, 416, 320, 224, 160)
**Axe Y Gauche :** FPS (0-20)
**Axe Y Droite :** Précision % (0-100%)

**Courbes :**
- 🔵 FPS (croissante vers résolutions basses)
- 🟢 Précision (décroissante vers résolutions basses)

**Point optimal marqué en ROUGE à 224×224 :**
```
┌──────────────────────┐
│  224×224 CHOISI      │
│  15 FPS + 91%        │
│  Meilleur compromis │
└──────────────────────┘
```

**Tableau comparatif (bas) :**

| Résolution | FPS | Précision | Choix |
|------------|-----|-----------|-------|
| 640×640 | 5 | 98% | ❌ |
| **224×224** | **15** | **91%** | ✅ |
| 160×160 | 18 | 82% | ❌ |

---

### SLIDE 17 : Objectifs Atteints
**Background :** Blanc

**Header :** "OBJECTIFS ATTEINTS ✅"

**Tableau de Bord (Dashboard style) :**

```
┌────────────────────────────────────────┐
│  FPS Temps Réel                        │
│  ██████████████████ 150% (15/10)       │
│  Objectif: 10 | Atteint: 15 ✅        │
└────────────────────────────────────────┘

┌────────────────────────────────────────┐
│  Précision Comptage                    │
│  ███████████████████ 103% (98%/95%)    │
│  Objectif: 95% | Atteint: 98% ✅      │
└────────────────────────────────────────┘

┌────────────────────────────────────────┐
│  Latence Feedback                      │
│  ██████████████████████ 250% (200/500) │
│  Objectif: <500ms | Atteint: 200ms ✅ │
└────────────────────────────────────────┘

┌────────────────────────────────────────┐
│  Budget                                │
│  ████████████████ 72% (360€/500€)      │
│  Objectif: <500€ | Dépensé: 360€ ✅   │
└────────────────────────────────────────┘
```

**Barres de progression vertes**
**Checkmarks verts ✅**

---

### SLIDE 18 : Limitations et Perspectives
**Background :** Blanc

**Header :** "LIMITATIONS & PERSPECTIVES"

**Layout :** 2 colonnes

**Colonne Gauche - Limitations ⚠️ :**

```
❌ Mono-utilisateur
   (confusion multi-personnes)

❌ 2 exercices seulement
   (squats, pompes)

⚠️ Luminosité minimale
   (300 lux requis)

⚠️ Voix robotique
   (eSpeak synthétique)
```

**Colonne Droite - Améliorations Futures ✨ :**

**Court Terme (3 mois) :**
- ✅ + Exercices (planks, lunges)
- ✅ TTS Cloud (voix naturelle)
- ✅ Multi-personnes (face recognition)

**Moyen Terme (6-12 mois) :**
- ✅ Caméra stéréo (profondeur 3D)
- ✅ Reconnaissance vocale
- ✅ Mode compétition

**Long Terme (1-2 ans) :**
- ✅ Jetson Orin (10× puissant)
- ✅ VR/AR coaching
- ✅ Plateforme SaaS

---

### SLIDE 19 : Applications et Débouchés
**Background :** Blanc

**Header :** "APPLICATIONS & MODÈLE ÉCONOMIQUE"

**Layout :** 3 zones

**Zone 1 - Secteurs (haut, 4 icônes) :**

```
🏋️           🏥            🏆           🎓
Fitness       Rééducation  Sport        Éducation
Grand Public  Médicale     Haut Niveau  & Formation
```

**Zone 2 - Modèle Économique (milieu) :**

**Produits :**
- Kit DIY : 360€
- Kit Assemblé : 600€
- Kit Pro : 1200€

**Abonnements :**
- Gratuit : 2 exercices
- Premium : 9.99€/mois
- Coach : 29.99€/mois

**Zone 3 - ROI Estimé (bas, encadré vert) :**

```
┌──────────────────────────────────┐
│  ANNÉE 1 : 120k€ revenus         │
│  • 100 kits × 600€ = 60k€       │
│  • 500 abos × 9.99€×12 = 60k€   │
└──────────────────────────────────┘
```

---

### SLIDE 20 : Conclusion & Questions
**Background :** Dégradé bleu foncé → bleu ciel (comme slide 1)

**Header :** "MERCI !" (blanc, centré, 48pt)

**Résumé Clés (blanc, bullet points) :**

```
✅ 98% précision comptage
✅ 15 FPS temps réel
✅ 200ms latence feedback
✅ 360€ budget (vs 1500€)
✅ 4.2/5 satisfaction utilisateurs
```

**Contact (bas, blanc, 20pt) :**
- 📧 [votre.email@edu.fr]
- 🔗 GitHub : [github.com/username/robot-gym]
- 📹 Vidéo démo : [youtube.com/...]

**Centre :**
```
QUESTIONS ?
```
(Blanc, 56pt, gras)

**Image :** Photo du système complet assemblé (si disponible)

---

## 🎯 INSTRUCTIONS FINALES POUR KIMI

### Éléments Visuels à Créer

1. **Icônes Personnalisées :**
   - Robot/fitness pour page titre
   - Caméra, servo, Jetson pour composants
   - Graphiques (barres, radar, ligne)
   - Checkmarks colorés (vert/rouge)

2. **Schémas :**
   - Architecture matérielle (blocs + flèches)
   - Architecture logicielle (couches)
   - Pipeline traitement (flux horizontal)
   - Squelette 17 keypoints

3. **Graphiques de Données :**
   - Barres comparatives (objectif vs atteint)
   - Radar satisfaction utilisateur
   - Courbes double (FPS + précision)
   - Barres de progression

4. **Animations (optionnel) :**
   - Apparition progressive bullets
   - Transition slides fluides
   - Zoom sur chiffres clés

### Cohérence Visuelle

- **Toutes les slides** : même header style (bande bleue)
- **Numérotation** : discrète coin haut droit
- **Footer** : logo université (si disponible)
- **Transitions** : simples, pas d'effets tape-à-l'œil
- **Fonts** : maximim 2 polices (titres + texte)

### Export Final

- Format : PowerPoint (.pptx)
- Ratio : 16:9 (standard)
- Qualité images : Haute résolution
- Poids fichier : <20 MB

---

## ✅ CHECKLIST DE VALIDATION

Avant de finaliser, vérifie :

- [ ] Les 20 slides sont présentes
- [ ] Palette de couleurs cohérente (bleu/vert/orange)
- [ ] Tous les chiffres clés présents (98%, 15 FPS, 200ms, 360€)
- [ ] Schémas clairs et lisibles
- [ ] Texte lisible (minimum 20pt)
- [ ] Marges généreuses
- [ ] Aucune faute d'orthographe
- [ ] Cohérence visuelle entre slides
- [ ] Format 16:9
- [ ] Slides numérotées

---

**GO ! Crée cette magnifique présentation ! 🚀**
