// Thnitek: every text of the app, in French (default, D21) and Arabic (right to left).
// HTML elements carry data-i18n="key" (text), data-i18n-aria="key" (aria-label) or
// data-i18n-placeholder="key"; app.js uses t("key", {name: value}) for texts it builds.

const STRINGS = {
  fr: {
    // Screen 1
    round_title: "Ma tournée",
    depart_now: "Départ maintenant ·",
    depot_label: "Départ",
    change: "Changer",
    deliveries: "Livraisons",
    count: "{n} adresse(s)",
    add_address: "Ajouter une adresse",
    organise: "Organiser ma tournée",
    remove_stop: "Retirer cette adresse",
    switch_language: "العربية",
    locating: "Recherche de votre position…",
    my_position: "Ma position actuelle",
    precision: "Précision ± {m} m",
    approximate: "Position approximative (± {m} m) : vérifiez ou changez",
    position_unavailable: "Position indisponible : touchez pour choisir.",
    choose_depot: "Choisir le point de départ",
    // Screen 2
    back: "Retour",
    new_address: "Nouvelle adresse",
    depot_title: "Point de départ",
    search_label: "Rechercher une adresse",
    search_placeholder: "Rue, quartier, lieu…",
    search_button: "Rechercher",
    use_my_position: "Utiliser ma position actuelle",
    confirm_place: "C'est ici",
    min_letters: "Tapez au moins 3 lettres.",
    searching: "Recherche…",
    search_failed: "La recherche ne répond pas. Réessayez dans un instant.",
    no_result: "Aucun résultat. Essayez un quartier ou un lieu proche.",
    which_one: "Laquelle est la bonne ?",
    // Screen 3
    stops: "arrêts",
    total: "au total",
    end: "fin",
    minutes: "≈ {n} min",
    minutes_exact: "{n} min",
    plan_note: "Heures estimées, 5 min par livraison, pas encore vérifiées à Tunis. Météo : prévision",
    start: "Démarrer",
    updating_position: "Mise à jour de votre position…",
    computing: "Calcul de la meilleure tournée… (le premier calcul peut prendre une minute)",
    plan_failed: "Le calcul a échoué. Vérifiez que le serveur tourne, puis réessayez.",
    out_of_zone: "Votre position est hors de la zone couverte (Grand Tunis). Choisissez un point de départ.",
    depot_far: "Le point de départ est à {m} m de la route la plus proche. Vérifiez le repère.",
    stop_far: "« {name} » est à {m} m de la route la plus proche. Vérifiez le repère.",
    weather_waiting: "Météo : en attente",
    weather_label: "Prévision : {label}, {t} °C",
    clear: "Dégagé", cloud: "Nuageux", rain: "Pluie", storm: "Orage",
    depot_marker: "Départ",
    // Screen 4
    consent_title: "Activer ma position pendant la tournée",
    reason_map: "Me voir sur la carte",
    reason_arrival: "Savoir quand j'arrive",
    reason_times: "Rendre les heures plus justes",
    consent_note: "Seulement pendant la tournée. Vous pouvez arrêter à tout moment.",
    activate: "Activer",
    not_now: "Pas maintenant",
    // Screen 5
    recenter: "Recentrer sur ma position",
    off_route: "Vous avez quitté le trajet.",
    replan: "Recalculer",
    arrived: "Vous êtes arrivé",
    delivered: "Livré",
    google_maps: "Ouvrir dans Google Maps",
    arrival: "Arrivée ≈ {time} · {distance}",
    next: "Ensuite : {name}",
    last: "Dernière livraison",
    progress: "{done} livraison(s) faite(s) sur {n}",
    you: "Vous",
    now: "Maintenant",
    in: "Dans {distance}",
    arrival_at: "Arrivée : {name}",
    straight: "Continuez tout droit",
    slight_left: "Légèrement à gauche",
    slight_right: "Légèrement à droite",
    left: "Tournez à gauche",
    right: "Tournez à droite",
    uturn: "Faites demi-tour",
    onto: "{turn} sur {street}",
    roundabout: "Au rond-point, {exit}",
    roundabout_towards: "Au rond-point, {exit} vers {street}",
    exit_straight: "continuez tout droit",
    exit_left: "sortez à gauche",
    exit_right: "sortez à droite",
    exit_uturn: "faites demi-tour",
    metres: "{n} m",
    kilometres: "{n} km",
    // Screen 6
    done_title: "Tournée terminée",
    done_count: "{n} livraison(s)",
    planned: "Prévu",
    actual: "Réel",
    new_round: "Nouvelle tournée",
    share_question: "Partager les temps et le trajet de cette tournée pour rendre les estimations plus justes ? Sans noms ni adresses de clients.",
    share_yes: "Partager",
    share_no: "Non merci",
    sharing: "Envoi…",
    shared: "Merci ! Tournée partagée.",
    share_failed: "Envoi impossible. Vérifiez la connexion et réessayez.",
    not_shared: "Rien n'a été envoyé.",
  },
  ar: {
    round_title: "جولتي",
    depart_now: "الانطلاق الآن ·",
    depot_label: "نقطة الانطلاق",
    change: "تغيير",
    deliveries: "التوصيلات",
    count: "العناوين: {n}",
    add_address: "إضافة عنوان",
    organise: "نظّم جولتي",
    remove_stop: "حذف هذا العنوان",
    switch_language: "Français",
    locating: "جارٍ تحديد موقعك…",
    my_position: "موقعي الحالي",
    precision: "الدقة ± {m} م",
    approximate: "موقع تقريبي (± {m} م): تحقّق أو غيّر",
    position_unavailable: "الموقع غير متاح: المس للاختيار.",
    choose_depot: "اختر نقطة الانطلاق",
    back: "رجوع",
    new_address: "عنوان جديد",
    depot_title: "نقطة الانطلاق",
    search_label: "ابحث عن عنوان",
    search_placeholder: "شارع، حي، مكان…",
    search_button: "بحث",
    use_my_position: "استعمل موقعي الحالي",
    confirm_place: "هنا بالضبط",
    min_letters: "اكتب 3 أحرف على الأقل.",
    searching: "جارٍ البحث…",
    search_failed: "البحث لا يستجيب. أعد المحاولة بعد قليل.",
    no_result: "لا توجد نتائج. جرّب حيًّا أو مكانًا قريبًا.",
    which_one: "أيّها الصحيح؟",
    stops: "محطات",
    total: "المجموع",
    end: "النهاية",
    minutes: "≈ {n} د",
    minutes_exact: "{n} د",
    plan_note: "أوقات تقديرية، 5 دقائق لكل توصيلة، لم يتم التحقق منها بعد في تونس. الطقس: توقعات",
    start: "ابدأ",
    updating_position: "جارٍ تحديث موقعك…",
    computing: "جارٍ حساب أفضل جولة… (قد يستغرق الحساب الأول دقيقة)",
    plan_failed: "فشل الحساب. تأكد أن الخادم يعمل ثم أعد المحاولة.",
    out_of_zone: "موقعك خارج المنطقة المشمولة (تونس الكبرى). اختر نقطة انطلاق.",
    depot_far: "نقطة الانطلاق تبعد {m} م عن أقرب طريق. تحقّق من العلامة.",
    stop_far: "«{name}» يبعد {m} م عن أقرب طريق. تحقّق من العلامة.",
    weather_waiting: "الطقس: في الانتظار",
    weather_label: "التوقعات: {label}، {t} °م",
    clear: "صحو", cloud: "غائم", rain: "مطر", storm: "عاصفة",
    depot_marker: "الانطلاق",
    consent_title: "تفعيل موقعي أثناء الجولة",
    reason_map: "أرى نفسي على الخريطة",
    reason_arrival: "أعرف متى أصل",
    reason_times: "أوقات أدق",
    consent_note: "فقط أثناء الجولة. يمكنك الإيقاف في أي وقت.",
    activate: "تفعيل",
    not_now: "ليس الآن",
    recenter: "التمركز على موقعي",
    off_route: "لقد خرجت عن المسار.",
    replan: "إعادة الحساب",
    arrived: "وصلت",
    delivered: "تم التسليم",
    google_maps: "افتح في خرائط Google",
    arrival: "الوصول ≈ {time} · {distance}",
    next: "بعدها: {name}",
    last: "آخر توصيلة",
    progress: "{done} من {n} توصيلات تمت",
    you: "أنت",
    now: "الآن",
    in: "بعد {distance}",
    arrival_at: "الوصول: {name}",
    straight: "واصل مباشرة",
    slight_left: "انعطف قليلًا إلى اليسار",
    slight_right: "انعطف قليلًا إلى اليمين",
    left: "انعطف يسارًا",
    right: "انعطف يمينًا",
    uturn: "استدر للخلف",
    onto: "{turn} نحو {street}",
    roundabout: "في المفترق الدائري، {exit}",
    roundabout_towards: "في المفترق الدائري، {exit} نحو {street}",
    exit_straight: "واصل مباشرة",
    exit_left: "اخرج يسارًا",
    exit_right: "اخرج يمينًا",
    exit_uturn: "استدر للخلف",
    metres: "{n} م",
    kilometres: "{n} كم",
    done_title: "انتهت الجولة",
    done_count: "التوصيلات: {n}",
    planned: "المتوقع",
    actual: "الفعلي",
    new_round: "جولة جديدة",
    share_question: "مشاركة أوقات ومسار هذه الجولة لجعل التقديرات أدق؟ دون أسماء أو عناوين الحرفاء.",
    share_yes: "مشاركة",
    share_no: "لا، شكرًا",
    sharing: "جارٍ الإرسال…",
    shared: "شكرًا! تمت مشاركة الجولة.",
    share_failed: "تعذّر الإرسال. تحقّق من الاتصال وأعد المحاولة.",
    not_shared: "لم يُرسل أي شيء.",
  },
};

// Dates and times: "ar-TN" writes Latin digits, as Tunisian signs and phones do
const LOCALES = { fr: "fr-TN", ar: "ar-TN" };

let language = localStorage.getItem("thnitek.language") === "ar" ? "ar" : "fr";

function t(key, values = {}) {
  const text = STRINGS[language][key] ?? STRINGS.fr[key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, name) => values[name] ?? "");
}

function locale() {
  return LOCALES[language];
}

// One decimal for km, in the language's style (8,5 km / 8.5 كم)
function formatNumber(value, decimals = 0) {
  return new Intl.NumberFormat(locale(), { maximumFractionDigits: decimals, minimumFractionDigits: decimals }).format(value);
}

function applyLanguage() {
  document.documentElement.lang = language;
  document.documentElement.dir = language === "ar" ? "rtl" : "ltr";
  for (const element of document.querySelectorAll("[data-i18n]")) element.textContent = t(element.dataset.i18n);
  for (const element of document.querySelectorAll("[data-i18n-aria]")) element.setAttribute("aria-label", t(element.dataset.i18nAria));
  for (const element of document.querySelectorAll("[data-i18n-placeholder]")) element.placeholder = t(element.dataset.i18nPlaceholder);
}

function setLanguage(newLanguage) {
  language = newLanguage;
  localStorage.setItem("thnitek.language", language);
  applyLanguage();
}
