"""Registry of indices maintained in the point-in-time universe.
group: 'broad' (original ten) or 'sectoral' (every index on niftyindices.com sectoral page).
aliases: normalised header names used in NSE Indices press releases (lowercase, no spaces, no 'index').
csv: current constituent file on niftyindices.com/IndexConstituent/ (legacy: older file names seen on Wayback).
nominal: stated constituent count (None = variable count index).
start: first date covered (2015-01-01 or launch date)."""
import os
ROOT = os.path.dirname(os.path.abspath(__file__))
IDX = {
 # ---------------- broad ----------------
 'NIFTY50':  dict(group='broad', name='NIFTY 50', csv='ind_nifty50list.csv', legacy=['ind_niftylist.csv','ind_cnxniftylist.csv'],
                  aliases=['nifty50','cnxnifty','nifty'], nominal=50, start='2015-01-01'),
 'SENSEX':   dict(group='broad', name='S&P BSE SENSEX / BSE SENSEX', csv=None, legacy=[], aliases=[], nominal=30, start='2015-01-01', provider='BSE'),
 'NIFTYBANK':dict(group='broad', name='NIFTY BANK', csv='ind_niftybanklist.csv', legacy=['ind_cnxbanklist.csv','ind_banknifty.csv'],
                  aliases=['niftybank','cnxbank','banknifty'], nominal=None, start='2015-01-01'),
 'NIFTYNEXT50':dict(group='broad', name='NIFTY NEXT 50', csv='ind_niftynext50list.csv', legacy=['ind_jrniftylist.csv','ind_niftyjuniorlist.csv','ind_cnxniftyjuniorlist.csv','ind_juniorlist.csv'],
                  aliases=['niftynext50','cnxniftyjunior','niftyjunior','cnxjunior'], nominal=50, start='2015-01-01'),
 'NIFTY100': dict(group='broad', name='NIFTY 100', csv='ind_nifty100list.csv', legacy=['ind_cnx100list.csv'],
                  aliases=['nifty100','cnx100'], nominal=100, start='2015-01-01'),
 'NIFTY500': dict(group='broad', name='NIFTY 500', csv='ind_nifty500list.csv', legacy=['ind_cnx500list.csv'],
                  aliases=['nifty500','cnx500'], nominal=500, start='2015-01-01'),
 'NIFTYMIDCAP150': dict(group='broad', name='NIFTY MIDCAP 150', csv='ind_niftymidcap150list.csv', legacy=[],
                  aliases=['niftymidcap150'], nominal=150, start='2016-04-01'),
 'NIFTYSMALLCAP250': dict(group='broad', name='NIFTY SMALLCAP 250', csv='ind_niftysmallcap250list.csv', legacy=[],
                  aliases=['niftysmallcap250'], nominal=250, start='2016-04-01'),
 'NIFTYFINSERV': dict(group='broad', name='NIFTY FINANCIAL SERVICES', csv='ind_niftyfinancelist.csv', legacy=['ind_cnxfinancelist.csv'],
                  aliases=['niftyfinancialservices','cnxfinance','niftyfinance'], nominal=20, start='2015-01-01'),
 'NIFTYIT':  dict(group='broad', name='NIFTY IT', csv='ind_niftyitlist.csv', legacy=['ind_cnxitlist.csv'],
                  aliases=['niftyit','cnxit'], nominal=10, start='2015-01-01'),
 # ---------------- sectoral (niftyindices.com/indices/equity/sectoral-indices) ----------------
 'NIFTYAUTO': dict(group='sectoral', name='NIFTY AUTO', csv='ind_niftyautolist.csv', legacy=['ind_cnxautolist.csv'], aliases=['niftyauto','cnxauto'], nominal=None, start='2015-01-01'),
 'NIFTYFMCG': dict(group='sectoral', name='NIFTY FMCG', csv='ind_niftyfmcglist.csv', legacy=['ind_cnxfmcglist.csv'], aliases=['niftyfmcg','cnxfmcg'], nominal=None, start='2015-01-01'),
 'NIFTYMEDIA': dict(group='sectoral', name='NIFTY MEDIA', csv='ind_niftymedialist.csv', legacy=['ind_cnxmedialist.csv'], aliases=['niftymedia','cnxmedia'], nominal=None, start='2015-01-01'),
 'NIFTYMETAL': dict(group='sectoral', name='NIFTY METAL', csv='ind_niftymetallist.csv', legacy=['ind_cnxmetallist.csv'], aliases=['niftymetal','cnxmetal'], nominal=None, start='2015-01-01'),
 'NIFTYPHARMA': dict(group='sectoral', name='NIFTY PHARMA', csv='ind_niftypharmalist.csv', legacy=['ind_cnxpharmalist.csv'], aliases=['niftypharma','cnxpharma'], nominal=None, start='2015-01-01'),
 'NIFTYPSUBANK': dict(group='sectoral', name='NIFTY PSU BANK', csv='ind_niftypsubanklist.csv', legacy=['ind_cnxpsubanklist.csv'], aliases=['niftypsubank','cnxpsubank'], nominal=None, start='2015-01-01'),
 'NIFTYPVTBANK': dict(group='sectoral', name='NIFTY PRIVATE BANK', csv='ind_nifty_privatebanklist.csv', legacy=['ind_niftyprivatebanklist.csv'], aliases=['niftyprivatebank','niftypvtbank'], nominal=None, start='2016-01-05'),
 'NIFTYREALTY': dict(group='sectoral', name='NIFTY REALTY', csv='ind_niftyrealtylist.csv', legacy=['ind_cnxrealtylist.csv'], aliases=['niftyrealty','cnxrealty'], nominal=None, start='2015-01-01'),
 'NIFTYHEALTHCARE': dict(group='sectoral', name='NIFTY HEALTHCARE', csv='ind_niftyhealthcarelist.csv', legacy=[], aliases=['niftyhealthcare'], nominal=None, start='2020-11-18'),
 'NIFTYCONSRDURBL': dict(group='sectoral', name='NIFTY CONSUMER DURABLES', csv='ind_niftyconsumerdurableslist.csv', legacy=[], aliases=['niftyconsumerdurables','niftyindiaconsumerdurables'], nominal=None, start='2020-01-15'),
 'NIFTYOILGAS': dict(group='sectoral', name='NIFTY OIL & GAS', csv='ind_niftyoilgaslist.csv', legacy=[], aliases=['niftyoil&gas','niftyoilandgas','niftyoil&gasindex'], nominal=None, start='2020-01-15'),
 'NIFTYFINSRV2550': dict(group='sectoral', name='NIFTY FINANCIAL SERVICES 25/50', csv='ind_niftyfinancialservices25-50list.csv', legacy=[], aliases=['niftyfinancialservices25/50'], nominal=None, start='2020-05-20'),
 'NIFTYFINEXBANK': dict(group='sectoral', name='NIFTY FINANCIAL SERVICES EX-BANK', csv='ind_niftyfinancialservicesexbank_list.csv', legacy=[], aliases=['niftyfinancialservicesex-bank','niftyfinancialservicesexbank'], nominal=None, start='2022-02-02'),
 'NIFTYMSFINSERV': dict(group='sectoral', name='NIFTY MIDSMALL FINANCIAL SERVICES', csv='ind_niftymidsmallfinancailservice_list.csv', legacy=[], aliases=['niftymidsmallfinancialservices'], nominal=None, start='2022-08-03'),
 'NIFTYMSITTELE': dict(group='sectoral', name='NIFTY MIDSMALL IT & TELECOM', csv='ind_niftymidsmallitAndtelecom_list.csv', legacy=[], aliases=['niftymidsmallit&telecom','niftymidsmallitandtelecom','niftymidsmallit'], nominal=None, start='2022-08-03'),
 'NIFTYMSHEALTH': dict(group='sectoral', name='NIFTY MIDSMALL HEALTHCARE', csv='ind_niftymidsmallhealthcare_list.csv', legacy=[], aliases=['niftymidsmallhealthcare'], nominal=None, start='2022-08-03'),
 'NIFTY500HEALTH': dict(group='sectoral', name='NIFTY500 HEALTHCARE', csv='ind_nifty500Healthcare_list.csv', legacy=[], aliases=['nifty500healthcare'], nominal=None, start='2025-06-25'),
 'NIFTYCAPGOODS': dict(group='sectoral', name='NIFTY CAPITAL GOODS', csv='ind_niftyCapitalGoods_list.csv', legacy=[], aliases=['niftycapitalgoods'], nominal=None, start='2026-06-15'),
 'NIFTYCEMENT': dict(group='sectoral', name='NIFTY CEMENT', csv='ind_NiftyCement_list.csv', legacy=[], aliases=['niftycement'], nominal=None, start='2026-02-16'),
 'NIFTYCHEMICALS': dict(group='sectoral', name='NIFTY CHEMICALS', csv='ind_niftyChemicals_list.csv', legacy=[], aliases=['niftychemicals'], nominal=None, start='2025-03-11'),
 'NIFTYCOMMTRANS': dict(group='sectoral', name='NIFTY COMMERCIAL & TRANSPORT SERVICES', csv='ind_niftyCommercialTransportServices_list.csv', legacy=[], aliases=['niftycommercial&transportservices','niftycommercialandtransportservices'], nominal=None, start='2026-06-15'),
 'NIFTYCONSTRUCT': dict(group='sectoral', name='NIFTY CONSTRUCTION', csv='ind_niftyConstruction_list.csv', legacy=[], aliases=['niftyconstruction'], nominal=None, start='2026-06-15'),
 'NIFTYCONSSERV': dict(group='sectoral', name='NIFTY CONSUMER SERVICES', csv='ind_niftyConsumerServices_list.csv', legacy=[], aliases=['niftyconsumerservices'], nominal=None, start='2026-06-15'),
 'NIFTYHOSPITALS': dict(group='sectoral', name='NIFTY HOSPITALS', csv='ind_niftyHospitals_list.csv', legacy=[], aliases=['niftyhospitals'], nominal=None, start='2026-06-15'),
 'NIFTYHOUSINGFIN': dict(group='sectoral', name='NIFTY HOUSING FINANCE', csv='ind_niftyHousingFinance_list.csv', legacy=[], aliases=['niftyhousingfinance'], nominal=None, start='2026-06-15'),
 'NIFTYINSURANCE': dict(group='sectoral', name='NIFTY INSURANCE', csv='ind_niftyInsurance_list.csv', legacy=[], aliases=['niftyinsurance'], nominal=None, start='2026-06-15'),
 'NIFTYNBFC': dict(group='sectoral', name='NIFTY NBFC', csv='ind_niftyNBFC_list.csv', legacy=[], aliases=['niftynbfc'], nominal=None, start='2026-06-15'),
 'NIFTYPOWER': dict(group='sectoral', name='NIFTY POWER', csv='ind_niftyPower_list.csv', legacy=[], aliases=['niftypower'], nominal=None, start='2026-06-15'),
 'NIFTYREITSREALTY': dict(group='sectoral', name='NIFTY REITS & REALTY', csv='ind_niftyREITsRealty_list.csv', legacy=[], aliases=['niftyreits&realty','niftyreitsandrealty'], nominal=None, start='2026-03-02'),
 'NIFTYRETAIL': dict(group='sectoral', name='NIFTY RETAIL', csv='ind_niftyRetail_list.csv', legacy=[], aliases=['niftyretail'], nominal=None, start='2026-06-15'),
 'NIFTYTELECOM': dict(group='sectoral', name='NIFTY TELECOMMUNICATIONS', csv='ind_niftyTelecommunications_list.csv', legacy=[], aliases=['niftytelecommunications'], nominal=None, start='2026-06-15'),
}
SECTORAL_ALSO_IN_BROAD = {'NIFTYBANK','NIFTYFINSERV','NIFTYIT'}  # listed on the sectoral page; maintained under broad/
def group_dir(key):
    return f"{ROOT}/{IDX[key]['group']}"

LAUNCH_SOURCE = {  # NSE Indices launch press release (start = announcement date of launch)
 'NIFTYMIDCAP150':'ind_prs22022016_1.pdf (new broad structure, live from 1 Apr 2016)','NIFTYSMALLCAP250':'ind_prs22022016_1.pdf (new broad structure, live from 1 Apr 2016)',
 'NIFTYPVTBANK':'ind_prs05012016.pdf','NIFTYHEALTHCARE':'ind_prs18112020_1.pdf','NIFTYCONSRDURBL':'ind_prs15012020.pdf','NIFTYOILGAS':'ind_prs15012020.pdf',
 'NIFTYFINSRV2550':'ind_prs20052020.pdf','NIFTYFINEXBANK':'ind_prs02022022.pdf','NIFTYMSFINSERV':'ind_prs03082022.pdf','NIFTYMSITTELE':'ind_prs03082022.pdf','NIFTYMSHEALTH':'ind_prs03082022.pdf',
 'NIFTY500HEALTH':'ind_prs25062025.pdf','NIFTYCEMENT':'ind_prs16022026_1.pdf','NIFTYCHEMICALS':'ind_prs11032025.pdf','NIFTYREITSREALTY':'ind_prs02032026.pdf',
 **{k:'ind_prs15062026.pdf (11 sectoral indices)' for k in ['NIFTYCAPGOODS','NIFTYCOMMTRANS','NIFTYCONSTRUCT','NIFTYCONSSERV','NIFTYHOSPITALS','NIFTYHOUSINGFIN','NIFTYINSURANCE','NIFTYNBFC','NIFTYPOWER','NIFTYRETAIL','NIFTYTELECOM']}}
