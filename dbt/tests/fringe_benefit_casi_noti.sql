-- Casi noti con costo ACI fittizio di 0,50 EUR/km: base convenzionale 7.500 EUR.
{% set casi %}
(
    select * from (values
        -- regime previgente: le quattro fasce di CO2 e i loro estremi
        ('co2_60', 2026, 'ALTRA', 60, '2023-01-10', '2023-03-01', '2023-02-01', 0, false, 1875.00),
        ('co2_61', 2026, 'ALTRA', 61, '2023-01-10', '2023-03-01', '2023-02-01', 0, false, 2250.00),
        ('co2_160', 2026, 'ALTRA', 160, '2023-01-10', '2023-03-01', '2023-02-01', 0, false, 2250.00),
        ('co2_190', 2026, 'ALTRA', 190, '2023-01-10', '2023-03-01', '2023-02-01', 0, false, 3750.00),
        ('co2_191', 2026, 'ALTRA', 191, '2023-01-10', '2023-03-01', '2023-02-01', 0, false, 4500.00),
        -- circolare 10/E, par. 1.2: ordinato 10/7/2024, consegnato febbraio 2025
        ('circolare_transitorio', 2026, 'ALTRA', 120, '2024-07-10', '2025-02-15', '2025-02-01', 0, false, 2250.00),
        -- circolare 10/E, par. 1.3: consegna a luglio 2025, allora valore normale;
        -- il D.Lgs. 148/2026 estende il regime previgente a tutto il 2025
        ('esteso_2025', 2026, 'ALTRA', 120, '2024-12-01', '2025-07-15', '2025-07-01', 0, false, 2250.00),
        -- regime per alimentazione
        ('elettrica', 2026, 'ELETTRICA', 0, '2025-02-01', '2025-06-01', '2025-05-01', 0, false, 750.00),
        ('plugin', 2026, 'PLUGIN', 30, '2026-02-01', '2026-06-01', '2026-05-01', 0, false, 1500.00),
        ('altra', 2026, 'ALTRA', 120, '2026-02-01', '2026-06-01', '2026-05-01', 0, false, 3750.00),
        -- ordinato nel 2024 ma concesso nel 2026: regime per alimentazione
        ('ordine_vecchio', 2026, 'ALTRA', 120, '2024-12-01', '2026-01-15', '2026-01-10', 0, false, 3750.00),
        -- maggiorazione dopo il 31/12 del quinto anno: 2021 scatta nel 2027, non nel 2026
        ('quinto_anno', 2026, 'ALTRA', 120, '2021-01-10', '2021-03-01', '2021-02-01', 0, false, 2250.00),
        ('sesto_anno', 2027, 'ALTRA', 120, '2021-01-10', '2021-03-01', '2021-02-01', 0, false, 3375.00),
        -- accessori: +5% sul valore; trattenuta al dipendente in detrazione, mai sotto zero
        ('accessorio', 2026, 'ALTRA', 120, '2026-02-01', '2026-06-01', '2026-05-01', 0, true, 3937.50),
        ('trattenuta', 2026, 'ALTRA', 120, '2026-02-01', '2026-06-01', '2026-05-01', 1000, true, 2937.50),
        ('trattenuta_alta', 2026, 'ELETTRICA', 0, '2026-02-01', '2026-06-01', '2026-05-01', 5000, false, 0.00),
        -- fuori ambito: concesso prima del 1/7/2020 e periodo di imposta non coperto
        ('fuori_ambito', 2026, 'ALTRA', 120, '2020-01-10', '2020-06-30', '2020-06-01', 0, false, null),
        ('anno_non_coperto', 2025, 'ALTRA', 120, '2025-02-01', '2025-06-01', '2025-05-01', 0, false, null)
    ) as t (
        CD_CASO, NR_ANNO_IMPOSTA, CD_ALIMENTAZIONE, NR_EMISSIONE_CO2_GKM, S_ORDINE, S_CONCESSIONE,
        S_IMMATRICOLAZIONE, IM_TRATTENUTA_EUR, FL_ACCESSORIO, IM_ATTESO_EUR
    )
)
{% endset %}

with casi as (
    select
        *,
        S_ORDINE::date as DT_ORDINE,
        S_CONCESSIONE::date as DT_CONCESSIONE,
        S_IMMATRICOLAZIONE::date as DT_PRIMA_IMMATRICOLAZIONE,
        0.50 as IM_COSTO_ACI_EUR_KM
    from {{ casi }}
),

calcolo as (
    {{ regola_fringe_benefit('casi') }}
),

conteggio as (
    select
        CD_CASO,
        count(*) as NR_RIGHE
    from calcolo
    group by CD_CASO
)

select
    a.CD_CASO,
    a.IM_ATTESO_EUR,
    r.IM_FRINGE_BENEFIT_EUR,
    n.NR_RIGHE
from casi as a
left join calcolo as r on a.CD_CASO = r.CD_CASO
left join conteggio as n on a.CD_CASO = n.CD_CASO
where
    coalesce(n.NR_RIGHE, 0) != 1
    or a.IM_ATTESO_EUR::decimal(12, 2) is distinct from r.IM_FRINGE_BENEFIT_EUR::decimal(12, 2)
