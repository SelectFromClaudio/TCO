-- Righe L0 (ultima run di ogni giorno) = righe L1 = validi + quarantena.
with l0 as (
    select
        t.DT_ESTRAZIONE as DT_RILEVAZIONE,
        count(*) as NR_L0
    from {{ source('l0', 'T_MIMIT_PREZZO_CARBURANTE') }} as t
    where
        t.CD_RUN = (
            select max(u.CD_RUN) from {{ source('l0', 'T_MIMIT_PREZZO_CARBURANTE') }} as u
            where u.DT_ESTRAZIONE = t.DT_ESTRAZIONE
        )
    group by t.DT_ESTRAZIONE
),

l1 as (
    select
        DT_RILEVAZIONE,
        count(*) as NR_L1
    from {{ ref('ODS_MIMIT_PREZZO_CARBURANTE') }}
    group by DT_RILEVAZIONE
),

l2 as (
    select
        DT_RILEVAZIONE,
        count(*) as NR_L2
    from (
        select DT_RILEVAZIONE from {{ ref('WK_PREZZO_CARBURANTE_GIORNO') }}
        union all
        select DT_RILEVAZIONE from {{ ref('SC_ODS_MIMIT_PREZZO_CARBURANTE') }}
    )
    group by DT_RILEVAZIONE
)

select *
from l0
full join l1 using (DT_RILEVAZIONE)
full join l2 using (DT_RILEVAZIONE)
where NR_L0 is distinct from NR_L1 or NR_L1 is distinct from NR_L2
