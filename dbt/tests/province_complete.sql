-- 107 province in 21 enti; NA (Napoli) non deve diventare null.
select count(*) as NR_PROVINCIA_N
from {{ ref('RF_PROVINCIA') }}
having
    count(*) != 107
    or count(distinct CD_REGIONE) != 21
    or count(*) filter (where CD_PROVINCIA = 'NA') != 1
