"""Écoles d'ingénieurs du Maroc et domaines email de leur université.

Les domaines sont rattachés à l'université : la plupart des écoles publiques
(ENSA, ENSAM, EMI, ENSIAS…) donnent à leurs étudiants une adresse de leur
université. Les sous-domaines sont acceptés (ex. edu.uca.ac.ma pour uca.ac.ma).

⚠ Seuls um6p.ma, um5.ac.ma et aui.ma sont confirmés par une source publique ;
les autres suivent le domaine officiel de l'établissement et doivent être
vérifiés avec les étudiants. Ils se corrigent dans le back-office
(Communautés → Universités), sans toucher au code.
"""

# (nom de l'université, sigle, ville, domaines, [(sigle école, nom complet, ville), ...])
UNIVERSITIES = [
    ("Université Mohammed VI Polytechnique", "UM6P", "Benguerir", "um6p.ma", [
        ("UM6P", "Université Mohammed VI Polytechnique – campus de Benguerir", "Benguerir"),
        ("EMINES", "EMINES – School of Industrial Management", "Benguerir"),
    ]),
    ("Université Mohammed V de Rabat", "UM5", "Rabat", "um5.ac.ma, um5r.ac.ma, ensias.ma, emi.ac.ma", [
        ("EMI", "École Mohammadia d'Ingénieurs", "Rabat"),
        ("ENSIAS", "École Nationale Supérieure d'Informatique et d'Analyse des Systèmes", "Rabat"),
        ("ENSAM", "École Nationale Supérieure d'Arts et Métiers", "Rabat"),
    ]),
    ("Université Hassan II de Casablanca", "UH2C", "Casablanca", "univh2c.ma, ensem.ac.ma", [
        ("ENSEM", "École Nationale Supérieure d'Électricité et de Mécanique", "Casablanca"),
        ("ENSAM", "École Nationale Supérieure d'Arts et Métiers", "Casablanca"),
        ("ENSET", "École Normale Supérieure de l'Enseignement Technique", "Mohammedia"),
    ]),
    ("Université Cadi Ayyad", "UCA", "Marrakech", "uca.ac.ma, uca.ma", [
        ("ENSA", "École Nationale des Sciences Appliquées", "Marrakech"),
        ("ENSA", "École Nationale des Sciences Appliquées", "Safi"),
    ]),
    ("Université Ibn Zohr", "UIZ", "Agadir", "uiz.ac.ma", [
        ("ENSA", "École Nationale des Sciences Appliquées", "Agadir"),
    ]),
    ("Université Abdelmalek Essaâdi", "UAE", "Tétouan", "uae.ac.ma", [
        ("ENSA", "École Nationale des Sciences Appliquées", "Tanger"),
        ("ENSA", "École Nationale des Sciences Appliquées", "Tétouan"),
        ("ENSA", "École Nationale des Sciences Appliquées", "Al Hoceïma"),
    ]),
    ("Université Ibn Tofaïl", "UIT", "Kénitra", "uit.ac.ma", [
        ("ENSA", "École Nationale des Sciences Appliquées", "Kénitra"),
    ]),
    ("Université Sidi Mohamed Ben Abdellah", "USMBA", "Fès", "usmba.ac.ma", [
        ("ENSA", "École Nationale des Sciences Appliquées", "Fès"),
    ]),
    ("Université Mohammed Premier", "UMP", "Oujda", "ump.ac.ma", [
        ("ENSA", "École Nationale des Sciences Appliquées", "Oujda"),
    ]),
    ("Université Chouaïb Doukkali", "UCD", "El Jadida", "ucd.ac.ma", [
        ("ENSA", "École Nationale des Sciences Appliquées", "El Jadida"),
    ]),
    ("Université Hassan Premier", "UH1", "Settat", "uh1.ac.ma, uhp.ac.ma", [
        ("ENSA", "École Nationale des Sciences Appliquées", "Berrechid"),
    ]),
    ("Université Sultan Moulay Slimane", "USMS", "Béni Mellal", "usms.ac.ma", [
        ("ENSA", "École Nationale des Sciences Appliquées", "Khouribga"),
        ("ENSA", "École Nationale des Sciences Appliquées", "Béni Mellal"),
    ]),
    ("Université Moulay Ismaïl", "UMI", "Meknès", "umi.ac.ma", [
        ("ENSAM", "École Nationale Supérieure d'Arts et Métiers", "Meknès"),
    ]),
    ("Institut National des Postes et Télécommunications", "INPT", "Rabat", "inpt.ac.ma", [
        ("INPT", "Institut National des Postes et Télécommunications", "Rabat"),
    ]),
    ("École Hassania des Travaux Publics", "EHTP", "Casablanca", "ehtp.ac.ma", [
        ("EHTP", "École Hassania des Travaux Publics", "Casablanca"),
    ]),
    ("Institut National de Statistique et d'Économie Appliquée", "INSEA", "Rabat", "insea.ac.ma", [
        ("INSEA", "Institut National de Statistique et d'Économie Appliquée", "Rabat"),
    ]),
    ("École Nationale de l'Industrie Minérale", "ENIM", "Rabat", "enim.ac.ma", [
        ("ENIM", "École Nationale Supérieure des Mines de Rabat", "Rabat"),
    ]),
    ("Institut Agronomique et Vétérinaire Hassan II", "IAV", "Rabat", "iav.ac.ma", [
        ("IAV", "Institut Agronomique et Vétérinaire Hassan II", "Rabat"),
    ]),
    ("École Centrale Casablanca", "ECC", "Casablanca", "centrale-casablanca.ma", [
        ("Centrale", "École Centrale Casablanca", "Casablanca"),
    ]),
    ("Université Al Akhawayn", "AUI", "Ifrane", "aui.ma", [
        ("AUI SSE", "Al Akhawayn – School of Science and Engineering", "Ifrane"),
    ]),
    ("Université Internationale de Rabat", "UIR", "Rabat", "uir.ac.ma", [
        ("UIR", "Université Internationale de Rabat – écoles d'ingénierie", "Rabat"),
    ]),
    ("École Marocaine des Sciences de l'Ingénieur", "EMSI", "Casablanca", "emsi.ma, emsi-edu.ma", [
        ("EMSI", "École Marocaine des Sciences de l'Ingénieur", "Casablanca"),
        ("EMSI", "École Marocaine des Sciences de l'Ingénieur", "Rabat"),
        ("EMSI", "École Marocaine des Sciences de l'Ingénieur", "Marrakech"),
    ]),
]


def load_schools(University, Community):
    """Crée ou complète universités et écoles (sans écraser les domaines modifiés en admin)."""
    created = 0
    for name, short, city, domains, schools in UNIVERSITIES:
        university, _ = University.objects.get_or_create(
            name=name, defaults={"short_name": short, "city": city, "email_domains": domains}
        )
        for school_short, school_name, school_city in schools:
            _, was_created = Community.objects.get_or_create(
                university=university, short_name=school_short, city=school_city,
                defaults={"name": school_name},
            )
            created += was_created
    return created
