-- Nessun impianto dell'ultima estrazione deve perdersi nell'interpretazione delle righe.
select distinct string_split(t.DE_RIGA, t.CD_SEPARATORE)[1] as EK_MIMIT_IMPIANTO
from {{ source('l0', 'T_MIMIT_IMPIANTO') }} as t
where
    t.CD_RUN = (
        select max(u.CD_RUN) from {{ source('l0', 'T_MIMIT_IMPIANTO') }} as u
        where u.DT_ESTRAZIONE = (
            select max(TS_ESTRAZIONE)::date from {{ ref('ODS_MIMIT_IMPIANTO_STORICO') }}
        )
    )
    and trim(string_split(t.DE_RIGA, t.CD_SEPARATORE)[1]) not in (
        select EK_MIMIT_IMPIANTO from {{ ref('ODS_MIMIT_IMPIANTO') }}
    )
