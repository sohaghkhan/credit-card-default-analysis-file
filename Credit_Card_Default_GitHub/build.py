from pathlib import Path
import hashlib, json, zipfile

root=Path('Credit_Card_Default')
name=root.name
report=name+'.Report'
model=name+'.SemanticModel'
definition=report+'/definition'
schema='https://developer.microsoft.com/json-schemas/fabric/'
def write(path,value):
    target=root/path
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def spec(path,**data):
    return {'$schema':schema+path+'/schema.json',**data}
def item(path,**data):
    return spec('item/report/'+path,**data)
def pbir(path,**data):
    return item('definition/'+path,**data)

write(name+'.pbip',spec('pbip/pbipProperties/1.0.0',version='1.0',artifacts=[{'report':{'path':report}}],settings={'enableAutoRecovery':True}))
write(report+'/definition.pbir',item('definitionProperties/2.0.0',version='4.0',datasetReference={'byPath':{'path':'../'+model}}))
write(model+'/definition.pbism',spec('item/semanticModel/definitionProperties/1.0.0',version='1.0'))
write(definition+'/version.json',pbir('versionMetadata/1.0.0',version='2.0.0'))
write(definition+'/report.json',pbir('report/3.0.0',themeCollection={'baseTheme':{'name':'CY24SU10','reportVersionAtImport':{'visual':'2.1.0','report':'3.0.0','page':'2.0.0'},'type':'SharedResources'}}))

bills=[f'Bill {i}' for i in range(1,7)]
payments=[f'Payment {i}' for i in range(1,7)]
raw=['Customer ID','Credit Limit','Sex Code','Education Code','Marital Code','Age','September Status']+[f'Status {i}' for i in range(2,7)]+bills+payments+['Default Flag']
raw_source=['ID']+[f'X{i}' for i in range(1,24)]+['Y']
def mjson(value):
    return json.dumps(value).replace('[','{').replace(']','}')
def num(name,hide=False):
    return {'name':name,'sourceColumn':name,'dataType':'int64','summarizeBy':'none',**({'isHidden':True} if hide else {})}
def label(name,sort=None):
    return {'name':name,'sourceColumn':name,'dataType':'string','summarizeBy':'none',**({'sortByColumn':sort} if sort else {})}
def source(text):
    return {'type':'m','expression':text.splitlines()}
def metric(name,expression,fmt='#,0'):
    return {'name':name,'expression':expression,'formatString':fmt}
keepers={'Credit Limit','Age','September Status'}
customer_cols=[num(n,n not in keepers) for n in raw]+[num('Credit Band Order',True)]
customer_cols += [label('Gender'),label('Education'),label('Marital Status'),label('Age Group'),label('Credit Limit Group','Credit Band Order'),label('Default Status')]
customer_m=f'''let
    Raw = Csv.Document(Web.Contents("https://archive.ics.uci.edu", [RelativePath="static/public/350/data.csv"]), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Raw, [PromoteAllScalars=true]),
    Renamed = Table.RenameColumns(Headers, {mjson(list(zip(raw_source,raw)))}),
    Typed = Table.TransformColumnTypes(Renamed, List.Transform(Table.ColumnNames(Renamed), each {{_, Int64.Type}})),
    Gender = Table.AddColumn(Typed, "Gender", each if [Sex Code] = 1 then "Male" else if [Sex Code] = 2 then "Female" else "Undocumented", type text),
    Education = Table.AddColumn(Gender, "Education", each if [Education Code] = 1 then "Graduate School" else if [Education Code] = 2 then "University" else if [Education Code] = 3 then "High School" else if [Education Code] = 4 then "Others" else "Undocumented (" & Text.From([Education Code]) & ")", type text),
    Marital = Table.AddColumn(Education, "Marital Status", each if [Marital Code] = 1 then "Married" else if [Marital Code] = 2 then "Single" else if [Marital Code] = 3 then "Others" else "Undocumented (" & Text.From([Marital Code]) & ")", type text),
    AgeGroup = Table.AddColumn(Marital, "Age Group", each if [Age] <= 30 then "21–30" else if [Age] <= 40 then "31–40" else if [Age] <= 50 then "41–50" else if [Age] <= 60 then "51–60" else "61–79", type text),
    Band = Table.AddColumn(AgeGroup, "Credit Band Order", each if [Credit Limit] <= 50000 then 1 else if [Credit Limit] <= 100000 then 2 else if [Credit Limit] <= 200000 then 3 else if [Credit Limit] <= 300000 then 4 else if [Credit Limit] <= 500000 then 5 else 6, Int64.Type),
    CreditGroup = Table.AddColumn(Band, "Credit Limit Group", each {{"10k–50k","50k–100k","100k–200k","200k–300k","300k–500k","500k–1M"}}{{[Credit Band Order]-1}}, type text),
    DefaultStatus = Table.AddColumn(CreditGroup, "Default Status", each if [Default Flag] = 1 then "Default" else "No Default", type text)
in
    DefaultStatus'''
monthly_m=f'''let
    Source = Customers,
    Months = {{"September","August","July","June","May","April"}},
    MonthlyRows = List.Transform({{1..6}}, (i) =>
        let
            Suffix = Text.From(i),
            Selected = Table.SelectColumns(Source, {{"Customer ID", "Bill " & Suffix, "Payment " & Suffix}}),
            Renamed = Table.RenameColumns(Selected, {{{{"Bill " & Suffix,"Bill Amount"}},{{"Payment " & Suffix,"Payment Amount"}}}}),
            Number = Table.AddColumn(Renamed, "Month Number", each 10-i, Int64.Type),
            Month = Table.AddColumn(Number, "Month", each Months{{i-1}}, type text)
        in Month),
    Combined = Table.Combine(MonthlyRows)
in
    Combined'''
customers={'name':'Customers','columns':customer_cols,'partitions':[{'name':'Customers','mode':'import','source':source(customer_m)}],
           'measures':[metric('Total Customers','COUNTROWS(Customers)'),
                       metric('Default Customers','SUM(Customers[Default Flag])'),
                       metric('Default Rate','DIVIDE([Default Customers], [Total Customers])','0.00%'),
                       metric('Average Credit Limit','AVERAGE(Customers[Credit Limit])','#,0 "NT$"')]}
monthly={'name':'Monthly Activity','columns':[num('Customer ID',True),num('Bill Amount'),num('Payment Amount'),num('Month Number',True),label('Month','Month Number')],
         'partitions':[{'name':'Monthly Activity','mode':'import','source':source(monthly_m)}],
         'measures':[metric('Average Bill','AVERAGE(\'Monthly Activity\'[Bill Amount])'),
                     metric('Average Payment','AVERAGE(\'Monthly Activity\'[Payment Amount])'),
                     metric('Payment to Bill Ratio','DIVIDE(SUM(\'Monthly Activity\'[Payment Amount]), SUM(\'Monthly Activity\'[Bill Amount]))','0.00%')]}
write(model+'/model.bim',{'name':name,'compatibilityLevel':1600,'model':{'culture':'en-US','defaultPowerBIDataSourceVersion':'powerBI_V3','sourceQueryCulture':'en-US','tables':[customers,monthly],
      'relationships':[{'name':'MonthlyCustomer','fromTable':'Monthly Activity','fromColumn':'Customer ID','toTable':'Customers','toColumn':'Customer ID'}],
      'annotations':[{'name':'PBI_QueryOrder','value':'["Customers","Monthly Activity"]'},{'name':'PBI_TimeIntelligenceEnabled','value':'0'}]}})

def identity(value):
    return hashlib.sha1(value.encode()).hexdigest()[:20]
def literal(value):
    return {'expr':{'Literal':{'Value':value}}}
def setting(**props):
    return [{'properties':props}]
def field(table,prop,kind='Column'):
    return {kind:{'Expression':{'SourceRef':{'Entity':table}},'Property':prop}}
def projection(f):
    data=next(iter(f.values()))
    return {'field':f,'queryRef':data['Expression']['SourceRef']['Entity']+'.'+data['Property'],'nativeQueryRef':data['Property']}
def query(roles,sort=None):
    result={'queryState':{r:{'projections':[projection(f) for f in fs]} for r,fs in roles.items()}}
    if sort:
        result['sortDefinition']={'sort':[{'field':sort,'direction':'Ascending'}],'isDefaultSort':False}
    return result
def visual(page,key,typ,pos,roles=None,title=None,sort=None,objects=None):
    vid=identity(page+key)
    x,y,w,h=pos
    v={'visualType':typ,'drillFilterOtherVisuals':True}
    if roles:
        v['query']=query(roles,sort)
    if objects:
        v['objects']=objects
    if title:
        v['visualContainerObjects']={'title':setting(show=literal('true'),text=literal("'"+title.replace("'","''")+"'"))}
    write(f'{definition}/pages/{page}/visuals/{vid}/visual.json',pbir('visualContainer/2.7.0',name=vid,
          position={'x':x,'y':y,'width':w,'height':h,'z':y*100+x,'tabOrder':y*100+x},visual=v))
c=lambda n:field('Customers',n)
cm=lambda n:field('Customers',n,'Measure')
m=lambda n:field('Monthly Activity',n,'Measure')
def note(page,key,x,y,w,h,value,size,color='#253D56',bold=False):
    run={'value':value,'textStyle':{'fontFamily':'Segoe UI','fontSize':f'{size}pt','color':color,**({'fontWeight':'bold'} if bold else {})}}
    visual(page,key,'textbox',(x,y,w,h),objects=setting_map(run))
def setting_map(run):
    return {'general':setting(paragraphs=[{'textRuns':[run]}])}
pages=[]
def page(title,description):
    p=identity(title)
    pages.append(p)
    write(f'{definition}/pages/{p}/page.json',pbir('page/2.0.0',name=p,displayName=title,displayOption='FitToPage',width=1280,height=720))
    note(p,'heading',22,10,1230,54,title,30,bold=True)
    note(p,'subheading',25,65,1220,34,description,12)
    return p
def slicer(p,n,x,w=284):
    visual(p,n+' slicer','slicer',(x,109,w,69),{'Values':[c(n)]},objects={'data':setting(mode=literal("'Dropdown'"))})
def chart(p,title,category,measure,pos,typ='columnChart',series=None,tooltip=None):
    roles={'Category':[category],'Y':[measure]}
    if series:
        roles['Series']=[series]
    if tooltip:
        roles['Tooltips']=tooltip
    visual(p,title,typ,pos,roles,title,category)

p=page('Credit Card Default Overview','Taiwan credit card clients • April–September 2005 repayment history • Next-month default')
for i,n in enumerate(['Gender','Age Group','Credit Limit Group','Education']):
    slicer(p,n,24+312*i)
for i,n in enumerate(['Total Customers','Default Customers','Default Rate','Average Credit Limit']):
    visual(p,n,'card',(24+i*312,194,296,104),{'Values':[cm(n)]})
chart(p,'Default Rate by September Repayment Status',c('September Status'),cm('Default Rate'),(24,315,608,325),tooltip=[cm('Total Customers'),cm('Default Customers')])
chart(p,'Default Rate by Credit Limit Group (NT$)',c('Credit Limit Group'),cm('Default Rate'),(648,315,608,325),tooltip=[cm('Total Customers'),cm('Default Customers')])
note(p,'footnote',22,657,1235,51,'Source  UCI Machine Learning Repository • Positive September status codes indicate months of delay. Hover over bars for customer counts.',10)

p=page('Customer Segments','Compare the next-month default rate across customer groups. Hover over a bar for the group size.')
for i,n in enumerate(['Gender','Age Group','Education','Marital Status']):
    slicer(p,n,24+312*i)
for i,n in enumerate(['Gender','Age Group','Education','Marital Status']):
    chart(p,'Default Rate by '+n,c(n),cm('Default Rate'),(24+(i%2)*624,188+(i//2)*250,608,242),'barChart' if n=='Education' else 'columnChart',tooltip=[cm('Total Customers'),cm('Default Customers')])
note(p,'footnote',22,690,1235,25,'Undocumented categories retain the source codes used in the notebook.',10)

p=page('Monthly Bills and Payments','April–September 2005 • NT$ per customer per month • Groups defined by next-month default status')
for i,n in enumerate(['Gender','Age Group','Credit Limit Group','Default Status']):
    slicer(p,n,24+312*i)
month=field('Monthly Activity','Month')
for i,n in enumerate(['Average Bill','Average Payment']):
    chart(p,n+' by Default Status',month,m(n),(24+624*i,190,608,355),'lineChart',c('Default Status'))
visual(p,'ratio','tableEx',(24,557,608,133),{'Values':[c('Default Status'),m('Payment to Bill Ratio')]},'Six-Month Payment-to-Bill Ratio')
note(p,'definition',650,574,590,75,'The six-month ratio divides total recorded payments by total recorded bills for the selected customers.',12)
write(definition+'/pages/pages.json',pbir('pagesMetadata/1.0.0',pageOrder=pages,activePageName=pages[0]))

(root/'START_HERE.txt').write_text('''CREDIT CARD DEFAULT | POWER BI DESKTOP

1. Extract the entire ZIP and keep both folders beside Credit_Card_Default.pbip.
2. Open Credit_Card_Default.pbip in a current Windows Power BI Desktop release.
   If Desktop asks, enable Power BI Project and enhanced report format (PBIR)
   in File > Options and settings > Options > Preview features, then restart.
3. Select Home > Refresh. For archive.ics.uci.edu select Anonymous if asked.
   The first refresh downloads the official UCI CSV. Internet access is required.
4. After refresh, the unfiltered Overview should show 30,000 total customers,
   6,636 default customers, 22.12% default rate and an average limit of NT$167,484.
5. If a single .pbix file is needed, use File > Save as and select .pbix.

Model notes
- All original client records are retained, matching the notebook's primary analysis.
  Its 35 exact duplicate feature/target combinations were checked separately.
- Customers filter Monthly Activity via the UCI customer ID. Monthly Activity
  pivots the original six pairs of bill/payment columns into monthly rows.
- Exact credit bands follow the notebook's upper-inclusive cutoffs. Status
  codes -2, -1 and 0 are displayed using the source codes.
- The report covers descriptive default, segmentation and payment trends.
  The notebook's chi-square test and correlation matrix are outside the report.
- The project files were structurally inspected. Desktop opening, refresh and
  visual rendering require Windows Power BI Desktop and were not run here.

Data credit
I-Cheng Yeh (2009). Default of Credit Card Clients [Dataset].
UCI Machine Learning Repository. https://doi.org/10.24432/C55S3H
License: CC BY 4.0. Source columns renamed and grouped for reporting.
https://creativecommons.org/licenses/by/4.0/
''',encoding='utf-8')

# Verify file resolution, visual bounds, and field bindings in the built project.
project=json.loads((root/(name+'.pbip')).read_text())
assert (root/project['artifacts'][0]['report']['path']/'definition.pbir').is_file()
catalog={t['name']:{kind:{f['name'] for f in t.get(key,[])} for kind,key in [('Column','columns'),('Measure','measures')]} for t in [customers,monthly]}
for path in root.rglob('*.json'):
    obj=json.loads(path.read_text())
    if path.name!='visual.json':
        continue
    assert path.parent.name==obj['name']
    pos=obj['position']
    assert pos['x']+pos['width']<=1280 and pos['y']+pos['height']<=720
    for role in obj['visual'].get('query',{}).get('queryState',{}).values():
        for proj in role['projections']:
            kind,f=next(iter(proj['field'].items()))
            assert f['Property'] in catalog[f['Expression']['SourceRef']['Entity']][kind]
with zipfile.ZipFile(f'{name}_PowerBI.zip','w',zipfile.ZIP_DEFLATED) as bundle:
    for path in sorted(root.rglob('*')):
        if path.is_file():
            bundle.write(path,path.as_posix())
with zipfile.ZipFile(f'{name}_PowerBI.zip') as bundle:
    assert bundle.testzip() is None
    print(len(bundle.namelist()),'files validated')
