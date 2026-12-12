"""
Génère un dataset de CV et d'offres d'emploi (contexte marocain)
pour le projet NoSQL - Sujet 7 : Plateforme de recrutement.

Sortie :
  cvs.json     -> 3000 CV
  offres.json  -> 1000 offres
  cvs.csv / offres.csv (mêmes données, format tableau)

Utilisation :  python generer_dataset.py
Aucune librairie externe nécessaire.
"""
import json, csv, random

random.seed(42)
NB_CV, NB_OFFRES = 3000, 1000

PRENOMS = ["Hajar", "Salma", "Imane", "Khadija", "Fatima Zahra", "Nora", "Yasmine", "Meryem", "Aya", "Hiba",
           "Sara", "Ikram", "Oumaima", "Chaimae", "Asmae", "Youssef", "Mohamed", "Amine", "Hamza", "Omar",
           "Anas", "Ayoub", "Mehdi", "Karim", "Reda", "Othmane", "Ilyas", "Zakaria", "Soufiane", "Badr"]
NOMS = ["El Amrani", "Benali", "Alaoui", "Bennani", "Tazi", "El Idrissi", "Chraibi", "Berrada", "Ouazzani",
        "El Fassi", "Lahlou", "Bouzidi", "Ait Taleb", "Amrani", "Kettani", "Ziani", "Hajji", "Mansouri",
        "Lebyed", "Azzouzi", "Belhaj", "Saidi", "Rami", "Naciri", "Ouali", "Sabri", "Moussaoui", "Haddad"]
VILLES = ["Casablanca", "Rabat", "Tanger", "Marrakech", "Fès", "Agadir", "Al Hoceima", "Tétouan",
          "Oujda", "Kénitra", "Meknès", "Mohammedia", "Nador", "Taza"]
ECOLES = ["ENSAH Al Hoceima", "ENSA Tanger", "ENSA Marrakech", "ENSIAS Rabat", "INPT Rabat", "EMI Rabat",
          "ENSET Mohammedia", "FST Fès", "FST Tanger", "ENCG Casablanca", "ENCG Tanger", "ISCAE Casablanca",
          "Université Mohammed V", "Université Abdelmalek Essaâdi", "OFPPT", "EST Casablanca"]
ENTREPRISES = ["OCP Group", "Maroc Telecom", "inwi", "Orange Maroc", "Attijariwafa Bank", "BMCE Bank of Africa",
               "CIH Bank", "Capgemini Maroc", "CGI Maroc", "Atos Maroc", "Sopra Banking", "Renault Tanger",
               "Stellantis Kénitra", "Royal Air Maroc", "ONCF", "Jumia Maroc", "Marjane", "Label'Vie",
               "Lydec", "Deloitte Maroc", "Ernst & Young Maroc", "Dell Casablanca", "Yazaki Maroc",
               "Webhelp Maroc", "Intelcia", "Majorel", "Hôpital Cheikh Khalifa", "Akdital", "Startup locale"]
CONTRATS = ["CDI", "CDD", "Stage PFE", "Stage", "Freelance", "Anapec"]
LANGUES = ["Arabe", "Français", "Anglais", "Espagnol", "Amazigh", "Allemand"]

# Chaque domaine : titres de postes, compétences, et phrases variées (pour le matching par le sens)
DOMAINES = {
    "Développement web": {
        "titres": ["Développeur Full Stack", "Développeur Back-end Java", "Développeur Front-end React",
                   "Ingénieur logiciel", "Développeur PHP Laravel", "Développeur Node.js"],
        "competences": ["Java", "Spring Boot", "JavaScript", "React", "Angular", "Node.js", "PHP", "Laravel",
                        "HTML/CSS", "API REST", "Git", "MySQL", "PostgreSQL", "Docker", "TypeScript"],
        "phrases": ["conception et développement d'applications web", "création d'API REST performantes",
                    "développement d'interfaces utilisateur modernes", "maintenance de plateformes en production",
                    "intégration de services back-end et bases de données", "travail en méthode agile Scrum"],
    },
    "Data et IA": {
        "titres": ["Data Engineer", "Data Scientist", "Data Analyst", "Ingénieur Machine Learning",
                   "Ingénieur Big Data", "Consultant BI"],
        "competences": ["Python", "SQL", "Pandas", "Spark", "Hadoop", "Power BI", "Tableau", "Machine Learning",
                        "Deep Learning", "TensorFlow", "Scikit-learn", "MongoDB", "Airflow", "ETL", "NLP"],
        "phrases": ["construction de pipelines de données", "analyse de données et création de tableaux de bord",
                    "entraînement de modèles de prédiction", "traitement de gros volumes de données",
                    "mise en place d'entrepôts de données", "visualisation et reporting décisionnel"],
    },
    "Réseaux et cybersécurité": {
        "titres": ["Administrateur systèmes et réseaux", "Ingénieur cybersécurité", "Technicien réseau",
                   "Analyste SOC", "Ingénieur Cloud DevOps"],
        "competences": ["Linux", "Windows Server", "Cisco", "TCP/IP", "Firewall", "VPN", "AWS", "Azure",
                        "Kubernetes", "Docker", "Ansible", "SIEM", "Pentest", "Active Directory"],
        "phrases": ["administration de serveurs et d'infrastructures", "sécurisation des systèmes d'information",
                    "surveillance des incidents de sécurité", "déploiement d'environnements cloud",
                    "configuration d'équipements réseau", "automatisation des déploiements"],
    },
    "Finance et comptabilité": {
        "titres": ["Comptable", "Contrôleur de gestion", "Analyste financier", "Auditeur junior",
                   "Chargé de clientèle bancaire"],
        "competences": ["Comptabilité générale", "Fiscalité marocaine", "Sage", "Excel avancé", "Audit",
                        "Contrôle de gestion", "Analyse financière", "IFRS", "SAP FI", "Trésorerie"],
        "phrases": ["tenue de la comptabilité et des déclarations fiscales", "élaboration des budgets et du reporting",
                    "analyse de la rentabilité", "audit des comptes annuels", "relation avec la clientèle bancaire"],
    },
    "Marketing et commercial": {
        "titres": ["Chargé de marketing digital", "Commercial terrain", "Community manager",
                   "Responsable commercial", "Chef de produit"],
        "competences": ["Marketing digital", "SEO", "Réseaux sociaux", "Google Ads", "Négociation",
                        "Prospection", "CRM Salesforce", "Canva", "Création de contenu", "Étude de marché"],
        "phrases": ["gestion des campagnes publicitaires en ligne", "animation des réseaux sociaux de la marque",
                    "prospection et fidélisation des clients", "développement du chiffre d'affaires",
                    "lancement de nouveaux produits"],
    },
    "Ressources humaines": {
        "titres": ["Chargé de recrutement", "Gestionnaire paie", "Responsable RH", "Assistant RH"],
        "competences": ["Recrutement", "Gestion de la paie", "Droit du travail marocain", "CNSS",
                        "Formation", "Gestion des talents", "Entretiens", "SIRH"],
        "phrases": ["sourcing et sélection de candidats", "gestion administrative du personnel",
                    "préparation de la paie et des déclarations CNSS", "organisation des plans de formation"],
    },
    "Industrie et logistique": {
        "titres": ["Ingénieur qualité", "Responsable logistique", "Ingénieur production",
                   "Technicien maintenance", "Supply chain planner"],
        "competences": ["Lean manufacturing", "ISO 9001", "Six Sigma", "Gestion des stocks", "SAP MM",
                        "AutoCAD", "Maintenance industrielle", "Planification", "5S", "Transport"],
        "phrases": ["amélioration continue des lignes de production", "gestion des flux et des stocks",
                    "maintenance préventive des équipements", "suivi de la qualité des produits",
                    "optimisation de la chaîne d'approvisionnement"],
    },
    "Santé": {
        "titres": ["Infirmier polyvalent", "Technicien de laboratoire", "Délégué médical", "Pharmacien assistant"],
        "competences": ["Soins infirmiers", "Analyses biologiques", "Hygiène hospitalière", "Accueil patients",
                        "Vaccination", "Pharmacologie", "Gestion des dossiers médicaux"],
        "phrases": ["prise en charge des patients", "réalisation d'analyses médicales",
                    "suivi des campagnes de vaccination", "promotion de produits pharmaceutiques"],
    },
}
ENTREPRISES_PAR_DOMAINE = {
    "Développement web": ["Capgemini Maroc", "CGI Maroc", "Atos Maroc", "Sopra Banking", "Jumia Maroc", "Dell Casablanca", "Maroc Telecom", "Startup locale"],
    "Data et IA": ["OCP Group", "inwi", "Orange Maroc", "Capgemini Maroc", "Attijariwafa Bank", "Jumia Maroc", "Deloitte Maroc", "Startup locale"],
    "Réseaux et cybersécurité": ["Maroc Telecom", "inwi", "Orange Maroc", "Atos Maroc", "Dell Casablanca", "CIH Bank", "Royal Air Maroc"],
    "Finance et comptabilité": ["Attijariwafa Bank", "BMCE Bank of Africa", "CIH Bank", "Deloitte Maroc", "Ernst & Young Maroc", "OCP Group", "Marjane"],
    "Marketing et commercial": ["Jumia Maroc", "Marjane", "Label'Vie", "Orange Maroc", "inwi", "Webhelp Maroc", "Intelcia", "Majorel"],
    "Ressources humaines": ["Webhelp Maroc", "Intelcia", "Majorel", "OCP Group", "Renault Tanger", "Lydec", "ONCF"],
    "Industrie et logistique": ["Renault Tanger", "Stellantis Kénitra", "Yazaki Maroc", "OCP Group", "Lydec", "ONCF", "Marjane"],
    "Santé": ["Hôpital Cheikh Khalifa", "Akdital", "Centre de santé régional", "Laboratoire d'analyses privé", "Pharmacie centrale"],
}
NIVEAUX = ["Bac+2", "Bac+3 (Licence)", "Bac+5 (Ingénieur)", "Bac+5 (Master)"]


def choisir(lst, a, b):
    return random.sample(lst, random.randint(a, min(b, len(lst))))


def generer_cv(i):
    domaine = random.choice(list(DOMAINES))
    d = DOMAINES[domaine]
    titre = random.choice(d["titres"])
    comps = choisir(d["competences"], 4, 8)
    exp = random.choice([0, 0, 1, 1, 2, 3, 4, 5, 6, 8, 10])
    phrases = choisir(d["phrases"], 2, 3)
    nom = f"{random.choice(PRENOMS)} {random.choice(NOMS)}"
    ville = random.choice(VILLES)
    ecole = random.choice(ECOLES)
    niveau = random.choice(NIVEAUX)
    experiences = [{"poste": random.choice(d["titres"]), "entreprise": random.choice(ENTREPRISES_PAR_DOMAINE[domaine]),
                    "duree_mois": random.randint(2, 36)} for _ in range(min(exp // 2 + (1 if exp else 0), 4))]
    resume = (f"{titre} avec {exp} an(s) d'expérience, basé(e) à {ville}. Diplômé(e) de {ecole} ({niveau}). "
              f"Expérience en {', '.join(phrases)}. Compétences : {', '.join(comps)}.")
    return {"_id": f"cv_{i:04d}", "nom": nom, "ville": ville, "titre": titre, "domaine": domaine,
            "competences": comps, "annees_experience": exp, "formation": {"ecole": ecole, "niveau": niveau},
            "langues": choisir(LANGUES, 2, 4), "experiences": experiences, "resume": resume}


def generer_offre(i):
    domaine = random.choice(list(DOMAINES))
    d = DOMAINES[domaine]
    titre = random.choice(d["titres"])
    comps = choisir(d["competences"], 3, 6)
    exp_min = random.choice([0, 1, 2, 3, 5])
    entreprise = random.choice(ENTREPRISES_PAR_DOMAINE[domaine])
    ville = random.choice(VILLES)
    contrat = random.choice(CONTRATS)
    missions = choisir(d["phrases"], 2, 3)
    description = (f"{entreprise} recrute un(e) {titre} ({contrat}) à {ville}. Missions : {', '.join(missions)}. "
                   f"Profil recherché : {exp_min} an(s) d'expérience minimum, maîtrise de {', '.join(comps)}.")
    return {"_id": f"offre_{i:04d}", "titre": titre, "entreprise": entreprise, "ville": ville,
            "domaine": domaine, "contrat": contrat, "competences_requises": comps,
            "experience_min": exp_min, "salaire_mad": random.choice([None, 4000, 6000, 8000, 10000, 15000, 20000]),
            "description": description}


cvs = [generer_cv(i) for i in range(1, NB_CV + 1)]
offres = [generer_offre(i) for i in range(1, NB_OFFRES + 1)]

with open("cvs.json", "w", encoding="utf-8") as f:
    json.dump(cvs, f, ensure_ascii=False, indent=1)
with open("offres.json", "w", encoding="utf-8") as f:
    json.dump(offres, f, ensure_ascii=False, indent=1)

# Versions CSV (listes jointes par ";")
with open("cvs.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "nom", "ville", "titre", "domaine", "competences", "annees_experience",
                "ecole", "niveau", "langues", "resume"])
    for c in cvs:
        w.writerow([c["_id"], c["nom"], c["ville"], c["titre"], c["domaine"], ";".join(c["competences"]),
                    c["annees_experience"], c["formation"]["ecole"], c["formation"]["niveau"],
                    ";".join(c["langues"]), c["resume"]])
with open("offres.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "titre", "entreprise", "ville", "domaine", "contrat", "competences_requises",
                "experience_min", "salaire_mad", "description"])
    for o in offres:
        w.writerow([o["_id"], o["titre"], o["entreprise"], o["ville"], o["domaine"], o["contrat"],
                    ";".join(o["competences_requises"]), o["experience_min"], o["salaire_mad"] or "",
                    o["description"]])

print(f"{len(cvs)} CV et {len(offres)} offres générés.")
