-- Casi calcolati a mano sulle regole 2026. Con contributi a zero il reddito coincide con la RAL,
-- così si provano i bordi esatti di scaglioni e detrazioni.
{% set casi %}
(
    select * from (values
        -- 4.600 - (1.910 + 1.190 x 0,6153) e somma del 4,8%
        ('bordo_20000', 2026, 20000, 0, 0, false, 19002.21),
        -- 6.440 - (1.910 + 65) - 1.000
        ('bordo_28000', 2026, 28000, 0, 0, false, 24535.00),
        -- 7.760 - (1.910 x 0,8181 + 65) - 1.000
        ('bordo_32000', 2026, 32000, 0, 0, false, 26867.57),
        -- 10.400 - 1.910 x 0,4545; cuneo azzerato
        ('bordo_40000', 2026, 40000, 0, 0, false, 30468.10),
        ('bordo_50000', 2026, 50000, 0, 0, false, 36300.00),
        -- il fringe benefit aumenta l'imponibile, non il denaro ricevuto
        ('con_fringe', 2026, 40000, 3750, 0, false, 28904.94),
        -- contributi 5.514 + 1% di 3.776
        ('prima_fascia', 2026, 60000, 0, 9.19, false, 38835.50),
        -- aliquota del 10%: niente contributo aggiuntivo
        ('senza_aggiuntiva', 2026, 60000, 0, 10, false, 38580.00),
        ('massimale', 2026, 130000, 0, 9.19, true, 75117.22),
        ('senza_massimale', 2026, 130000, 0, 9.19, false, 74669.69),
        -- fuori dalle regole caricate
        ('reddito_basso', 2026, 15000, 0, 0, false, null),
        ('anno_non_coperto', 2027, 40000, 0, 0, false, null)
    ) as t (
        CD_CASO, NR_ANNO_IMPOSTA, IM_RAL_EUR, IM_FRINGE_IMPONIBILE_EUR, PC_CONTRIBUTO_DIPENDENTE,
        FL_MASSIMALE, IM_ATTESO_EUR
    )
)
{% endset %}

with casi as (
    select * from {{ casi }}
),

calcolo as (
    {{ netto_dipendente('casi') }}
)

select
    a.CD_CASO,
    a.IM_ATTESO_EUR,
    c.IM_NETTO_EUR
from casi as a
left join calcolo as c on a.CD_CASO = c.CD_CASO
where
    (a.IM_ATTESO_EUR is null) != (c.IM_NETTO_EUR is null)
    or abs(a.IM_ATTESO_EUR - c.IM_NETTO_EUR) > 0.0051
