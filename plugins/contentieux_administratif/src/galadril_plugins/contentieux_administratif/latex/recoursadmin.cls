\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{recoursadmin}[2026/12/29 v3.0 Ecritures contentieuses administratives]
% Composition classique v2.8, enrichie des fonctions de la v3.0.
% Guide TACAA, signe le 15 decembre 2025 : recommandations non contraignantes.
% Les commandes structurent les ecritures sans prejuger de la recevabilite.

\LoadClass[a4paper,fontsize=11pt,DIV=12,BCOR=0mm,parskip=half,
  headings=normal,numbers=noenddot]{scrartcl}
\RequirePackage{iftex}
\ifPDFTeX
  \RequirePackage[T1]{fontenc}
  \RequirePackage[utf8]{inputenc}
\fi
\RequirePackage[french]{babel}
\IfFileExists{fourier.sty}{\RequirePackage{fourier}}{\RequirePackage{mathpazo}}
\ifXeTeX
  \RequirePackage[expansion=false,final]{microtype}
\else
  \RequirePackage[activate={true,nocompatibility},final]{microtype}
\fi
\RequirePackage{csquotes}
% XeTeX with the legacy T1 text fonts otherwise maps these to unrelated glyphs.
\ifXeTeX
  \catcode"00B2=13 \protected\def²{\textsuperscript{2}}
  \catcode"00B3=13 \protected\def³{\textsuperscript{3}}
\fi
\RequirePackage{enumitem}
\RequirePackage{array}
\RequirePackage{amsmath}
\RequirePackage{xcolor}
\RequirePackage{needspace}
\RequirePackage{lastpage}
\RequirePackage{scrlayer-scrpage}
\RequirePackage{etoolbox}
\RequirePackage{xparse}
\RequirePackage[unicode=true,pdfencoding=auto,pdflang={fr-FR}]{hyperref}
\IfFileExists{xurl.sty}{\RequirePackage{xurl}}{}
\RequirePackage{bookmark}
% Optional table helpers are absent from the pinned offline bundle.
\IfFileExists{booktabs.sty}{\RequirePackage{booktabs}}{}
\IfFileExists{longtable.sty}{\RequirePackage{longtable}}{}
\IfFileExists{tabularx.sty}{\RequirePackage{tabularx}}{}
\RequirePackage{graphicx}

% The offline XeTeX bundle uses T1 Fourier fonts. Map punctuation from
% UTF-8 data to encoded glyphs before reading the injected variables.
\ifXeTeX
  \catcode"00AB=\active \protected\def«{\guillemotleft{}}
  \catcode"00BB=\active \protected\def»{\guillemotright{}}
  \catcode"00BA=\active \protected\defº{\textsuperscript{o}}
  \catcode"00B0=\active \protected\def°{\textsuperscript{o}}
  \catcode"2019=\active \protected\def’{\textquoteright{}}
  \catcode"2018=\active \protected\def‘{\textquoteleft{}}
  \catcode"201C=\active \protected\def“{\textquotedblleft{}}
  \catcode"201D=\active \protected\def”{\textquotedblright{}}
  \catcode"2013=\active \protected\def–{\textendash{}}
  \catcode"2014=\active \protected\def—{\textemdash{}}
  \catcode"2026=\active \protected\def…{\ldots{}}
  \catcode"00A0=\active \protected\def {\nobreakspace{}}
  \catcode"202F=\active \protected\def {\,}
  \catcode"0153=\active \protected\defœ{\oe{}}
  \catcode"0152=\active \protected\defŒ{\OE{}}
  \catcode"20AC=\active \protected\def€{EUR}
\fi

\newcommand{\fontelogo}{\rmfamily\bfseries}

\setquotestyle{french}
\definecolor{TitreTexte}{HTML}{20242A}
\definecolor{MetaTexte}{HTML}{626A73}
% Deux valeurs de gris pour l'identification, sans variation de corps.
\definecolor{IdentificationTexte}{HTML}{424952}
\definecolor{FondTitre}{HTML}{F5F6F7}
\definecolor{Filet}{HTML}{B9BEC5}
\definecolor{LienJurisprudence}{HTML}{264866}
% Une couleur pour tous les liens reels, externes comme internes.
\colorlet{LienDocument}{LienJurisprudence}
\hypersetup{colorlinks=true,allcolors=LienDocument,linktoc=all,
  bookmarksnumbered=true,breaklinks=true}
\urlstyle{same}
\newcommand{\LiensEnNoir}{\hypersetup{allcolors=black}}
\newcommand{\LiensEnBleu}{\hypersetup{allcolors=LienDocument}}
% Palette qualitative Bright de Paul Tol (SRON/EPS/TN/09-002, v3.2).
\definecolor{StatBleu}{HTML}{4477AA}
\definecolor{StatCorail}{HTML}{EE6677}
\definecolor{StatVert}{HTML}{228833}
\definecolor{StatOcre}{HTML}{CCBB44}
\definecolor{StatCyan}{HTML}{66CCEE}
\definecolor{StatPrune}{HTML}{AA3377}
\definecolor{StatGris}{HTML}{BBBBBB}
\definecolor{FigureEncre}{HTML}{20242A}
\definecolor{FigureGrisFonce}{HTML}{565B62}
\definecolor{FigureGris}{HTML}{858A91}
\definecolor{FigureGrisClair}{HTML}{B9BEC5}
\definecolor{FigureFond}{HTML}{E8EAED}
% PGFPlots est facultatif. Les styles deviennent disponibles si le paquet
% est charge par l'auteur ou via \ActiverGraphiques dans le preambule.
\newcommand{\raConfigurerGraphiques}{%
  \pgfplotscreateplotcyclelist{recoursadmin couleurs}{%
    StatBleu,mark=*\\StatCorail,mark=square*\\StatVert,mark=triangle*\\%
    StatOcre,mark=diamond*\\StatCyan,mark=pentagon*\\StatPrune,mark=o\\StatGris,mark=x\\}%
  \pgfplotscreateplotcyclelist{recoursadmin gris}{%
    FigureEncre,solid,mark=*\\FigureGrisFonce,dashed,mark=square*\\%
    FigureGris,dashdotted,mark=triangle*\\FigureEncre,dotted,mark=diamond*\\%
    FigureGrisFonce,solid,mark=o\\}%
  \pgfplotscreateplotcyclelist{recoursadmin barres}{%
    draw=StatBleu,fill=StatBleu!65\\draw=StatCorail,fill=StatCorail!65\\%
    draw=StatVert,fill=StatVert!65\\draw=StatOcre,fill=StatOcre!65\\%
    draw=StatCyan,fill=StatCyan!65\\draw=StatPrune,fill=StatPrune!65\\%
    draw=StatGris,fill=StatGris!65\\}%
  \pgfplotsset{recoursadmin base/.style={width=.92\linewidth,height=.53\linewidth,
    axis lines=left,axis line style={FigureGrisFonce},tick align=outside,
    tick style={FigureGrisFonce},tick label style={font=\small},
    label style={font=\small},title style={font=\small\bfseries},
    legend style={font=\small,draw=none,fill=none},
    ymajorgrids=true,grid style={FigureFond},
    every axis plot/.append style={semithick}},
    recoursadmin statistiques/.style={recoursadmin base,cycle list name=recoursadmin couleurs},
    recoursadmin monochrome/.style={recoursadmin base,cycle list name=recoursadmin gris},
    recoursadmin histogramme/.style={recoursadmin base,ybar,cycle list name=recoursadmin barres}}%
}
\AddToHook{package/pgfplots/after}{\raConfigurerGraphiques}
\newcommand{\ActiverGraphiques}{\RequirePackage{pgfplots}\pgfplotsset{compat=1.18}}
\makeatletter\@onlypreamble\ActiverGraphiques\makeatother
\setkomafont{caption}{\normalfont\small}
\setkomafont{captionlabel}{\normalfont\small\bfseries\color{TitreTexte}}
\newcommand{\FigureSource}[1]{\par\smallskip{\footnotesize\color{MetaTexte}\raggedright Source : #1\par}}

\setlength{\parindent}{0pt}
\linespread{1.055}\selectfont
% Césures dissuadées, jamais interdites ; la justification reste active.
\pretolerance=100
\tolerance=700
\hyphenpenalty=650
\exhyphenpenalty=100
\doublehyphendemerits=12000
\finalhyphendemerits=6000
\brokenpenalty=200
\emergencystretch=1.2em
\widowpenalty=10000
\clubpenalty=10000
\displaywidowpenalty=10000
% Hierarchie du plan : I. / A. / 1° / a). Les numeros des paragraphes
% sont independants. Le quatrieme niveau reste un titre autonome.
\setkomafont{disposition}{\normalfont\bfseries\color{TitreTexte}}
\setkomafont{section}{\normalfont\bfseries\large\color{TitreTexte}}
\setkomafont{subsection}{\normalfont\bfseries\normalsize\color{TitreTexte}}
\setkomafont{subsubsection}{\normalfont\bfseries\normalsize\color{TitreTexte}}
\setkomafont{paragraph}{\normalfont\itshape\normalsize\color{TitreTexte}}

\setcounter{secnumdepth}{4}
\setcounter{tocdepth}{3}% augmenter à 4 pour inclure les alinéas
\renewcommand*{\thesection}{\Roman{section}}
\renewcommand*{\thesubsection}{\Alph{subsection}}
\renewcommand*{\thesubsubsection}{\arabic{subsubsection}\texorpdfstring{\textsuperscript{o}}{o}}
\renewcommand*{\theparagraph}{\alph{paragraph}}
% Destinations PDF uniques, meme lorsque les compteurs locaux recommencent.
\renewcommand*{\theHsection}{\arabic{section}}
\renewcommand*{\theHsubsection}{\arabic{section}.\arabic{subsection}}
\renewcommand*{\theHsubsubsection}{\arabic{section}.\arabic{subsection}.\arabic{subsubsection}}
\renewcommand*{\theHparagraph}{\arabic{section}.\arabic{subsection}.\arabic{subsubsection}.\arabic{paragraph}}
\renewcommand*{\sectionformat}{\thesection.\enskip}
\renewcommand*{\subsectionformat}{\thesubsection.\enskip}
\renewcommand*{\subsubsectionformat}{\thesubsubsection\enskip}
\renewcommand*{\paragraphformat}{\theparagraph)\enskip}
\RedeclareSectionCommand[beforeskip=1.45\baselineskip,afterskip=.5\baselineskip,afterindent=false]{section}
\RedeclareSectionCommand[beforeskip=.86\baselineskip,afterskip=.20\baselineskip,afterindent=false]{subsection}
\RedeclareSectionCommand[beforeskip=.68\baselineskip,afterskip=.15\baselineskip,afterindent=false]{subsubsection}
\RedeclareSectionCommand[runin=false,beforeskip=.60\baselineskip,afterskip=.15\baselineskip,afterindent=false]{paragraph}
\makeatletter
\renewcommand*{\sectionlinesformat}[4]{%
  \@hangfrom{\hskip #2#3}{%
    \Ifstr{#1}{section}{\MakeUppercase{#4}}{#4}}%
  \Ifstr{#1}{section}{%
    \par\nobreak\vspace{.29\baselineskip}%
    {\color{Filet}\hrule height .45pt}}{}%
}
\makeatother
% Les listes ne sont pas un second plan : tiret, cercle vide, puis carre.
\setlist[itemize]{itemsep=.22em,topsep=.32em,parsep=0pt,partopsep=0pt}
\setlist[itemize,1]{leftmargin=1.65em,label=\textendash}
\setlist[itemize,2]{leftmargin=1.60em,label=\ensuremath{\circ}}
\setlist[itemize,3]{leftmargin=1.55em,label=\ensuremath{\scriptstyle\bullet}}
\setlist[itemize,4]{leftmargin=1.55em,label=\textbullet}
\setlist[enumerate]{itemsep=.28em,topsep=.34em,parsep=0pt,partopsep=0pt}
\setlist[enumerate,1]{leftmargin=*,label=\arabic*.,ref=\arabic*}
\setlist[enumerate,2]{leftmargin=*,label=\alph*),ref=\theenumi.\alph*}
\setlist[enumerate,3]{leftmargin=*,label=\roman*),ref=\theenumii.\roman*}
% Liste reservee aux conclusions. Numero a la francaise : 1o, 2o...
\newlist{conclusions}{enumerate}{1}
\setlist[conclusions,1]{label=\arabic*\textsuperscript{o}),ref=\arabic*,leftmargin=*,align=left,itemsep=.48em,topsep=.40em,parsep=0pt}
% Table des matières : structure aérée, retraits stables et liens complets.
\newcommand{\raTocTitre}[1]{{\normalfont\normalsize\bfseries #1}}
\newcommand{\raTocSousTitre}[1]{{\normalfont\normalsize #1}}
\newcommand{\raTocPetitTitre}[1]{{\normalfont\normalsize #1}}
\newcommand{\raTocPage}[1]{{\normalfont\normalsize #1}}
\newcommand{\raTocLeader}{\leaders\hbox to .65em{\hss\textcolor{black}{.}\hss}\hfill}
\DeclareTOCStyleEntry[beforeskip=.72em,indent=0pt,numwidth=2.3em,
  entryformat=\raTocTitre,pagenumberformat=\raTocPage,linefill=\raTocLeader]{tocline}{section}
\DeclareTOCStyleEntry[beforeskip=.24em,indent=1.4em,numwidth=1.9em,
  entryformat=\raTocSousTitre,pagenumberformat=\raTocPage,linefill=\raTocLeader]{tocline}{subsection}
\DeclareTOCStyleEntry[beforeskip=.12em,indent=2.9em,numwidth=2em,
  entryformat=\raTocPetitTitre,pagenumberformat=\raTocPage,linefill=\raTocLeader]{tocline}{subsubsection}
\DeclareTOCStyleEntry[beforeskip=.10em,indent=4.4em,numwidth=1.9em,
  entryformat=\raTocPetitTitre,pagenumberformat=\raTocPage,linefill=\raTocLeader]{tocline}{paragraph}
\AfterTOCHead[toc]{\vspace{.35\baselineskip}}

\makeatletter
\newcommand{\ra@nom}{}
\newcommand{\ra@civilite}{}
\newcommand{\ra@adresse}{}
\newcommand{\ra@email}{}
\newcommand{\ra@qualite}{}
\newcommand{\ra@defendeur}{}
\newcommand{\ra@definitiondefendeur}{}
\newcommand{\ra@siege}{}
\newcommand{\ra@representation}{}
\newcommand{\ra@juridiction}{}
\newcommand{\ra@juridictioncourte}{}
\newcommand{\ra@adressegreffe}{}
\newcommand{\ra@ville}{}
\newcommand{\ra@date}{}
\newcommand{\ra@numero}{}
\newcommand{\ra@mode}{fond}
\newcommand{\ra@nature}{requete}
\newcommand{\ra@typememoire}{complementaire}
\newcommand{\ra@nummemoire}{}
\newcommand{\ra@soustitre}{}
\newcommand{\ra@titrelibre}{}
\newcommand{\ra@objet}{}
\newcommand{\ra@recipient}{}
\newcommand{\ra@qualifentete}{}
% Mentions de premiere page recommandees par le guide TACAA (sur declaration).
\newcommand{\ra@aide}{}
\newcommand{\ra@instancesliees}{}
\newcommand{\ra@mediation}{}
\newcommand{\ra@signalement}{}
\newcommand{\ra@decision}{}
\newif\ifRARequeteSommaire
\newif\ifRASousTitreProcedural
\RARequeteSommairefalse
\RASousTitreProceduralfalse

\newcommand{\ra@logo}{}
\newcommand{\ra@textelogo}{}
\newcommand{\ra@direction}{}
\newcommand{\ra@suivipar}{}

\newcommand{\DefinirEnteteInstitutionnel}[4]{%
  \gdef\ra@logo{#1}%
  \gdef\ra@textelogo{#2}%
  \gdef\ra@direction{#3}%
  \gdef\ra@suivipar{#4}%
}

\newcommand{\DefinirRequerant}[5]{%
  \gdef\ra@nom{#1}\gdef\ra@civilite{#2}\gdef\ra@adresse{#3}%
  \gdef\ra@email{#4}\gdef\ra@qualite{#5}}
\newcommand{\DefinirDefendeur}[4]{%
  \gdef\ra@defendeur{#1}\gdef\ra@definitiondefendeur{#2}%
  \gdef\ra@siege{#3}\gdef\ra@representation{#4}}
\newcommand{\DefinirJuridiction}[3]{%
  \gdef\ra@juridiction{#1}\gdef\ra@juridictioncourte{#2}%
  \gdef\ra@adressegreffe{#3}}

% The same catalogue drives validation, headings and PDF titles.
\newcommand{\ra@regime}[4]{%
  \csdef{ra@regime@#1}{#2}%
  \csdef{ra@requete@#1}{#3}%
  \csdef{ra@article@#1}{#4}}
\ra@regime{fond}{Recours au fond}{Requête introductive d'instance}{}
\ra@regime{rep}{Recours pour excès de pouvoir}{Requête introductive d'instance}{}
\ra@regime{plein-contentieux}{Plein contentieux}{Requête de plein contentieux}{}
\ra@regime{appel}{Appel}{Requête d'appel}{}
\ra@regime{cassation}{Cassation}{Pourvoi en cassation}{}
\ra@regime{autre}{}{Requête}{}
\ra@regime{suspension}{Référé-suspension}{Requête en référé-suspension}{L.~521-1}
\ra@regime{liberte}{Référé-liberté}{Requête en référé-liberté}{L.~521-2}
\ra@regime{conservatoire}{Référé conservatoire (mesures utiles)}{Requête en référé conservatoire}{L.~521-3}
\ra@regime{mesures-utiles}{Référé mesures utiles}{Requête en référé mesures utiles}{L.~521-3}
\ra@regime{modification}{Modification de mesures}{Requête en modification de mesures}{L.~521-4}
\ra@regime{constat}{Référé constat}{Requête en référé constat}{R.~531-1}
\ra@regime{expertise}{Référé expertise}{Requête en référé expertise}{R.~532-1}
\ra@regime{provision}{Référé provision}{Requête en référé provision}{R.~541-1}
\csdef{ra@memoire@replique}{Mémoire en réplique}
\csdef{ra@memoire@defense}{Mémoire en défense}
\csdef{ra@memoire@duplique}{Mémoire en duplique}
\csdef{ra@memoire@complementaire}{Mémoire complémentaire}
\csdef{ra@memoire@observations}{Mémoire en observations}
\csdef{ra@memoire@recapitulatif}{Mémoire récapitulatif}
\csdef{ra@acte@requete}{\csuse{ra@requete@\ra@mode}}
\csdef{ra@acte@memoire}{\csuse{ra@memoire@\ra@typememoire}}
\csdef{ra@acte@note}{Note}
\csdef{ra@acte@note-delibere}{Note en délibéré}
\csdef{ra@acte@bordereau}{Bordereau des pièces}
\csdef{ra@acte@courrier}{Correspondance contentieuse}

\ExplSyntaxOn
\cs_new_protected:Npn \ra@check #1#2
  {\regex_match:nnF {#1}{#2}
    {\ClassError{recoursadmin}{Invalid~identifier}{Check~the~reference~format.}}}
\cs_new_protected:Npn \ra@key #1
  {\ra@check{\A[A-Za-z0-9][A-Za-z0-9_.:\-]{0,95}\Z}{#1}}
\cs_new_protected:Npn \ra@required #1
  {\tl_if_blank:nT {#1}{\ClassError{recoursadmin}{Missing~value}{Supply~a~nonblank~value.}}}
\cs_new_protected:Npn \ra@numeric #1
  {\ra@check{\A[1-9][0-9]{0,3}\Z}{#1}}
\ExplSyntaxOff
\newcommand{\ra@choice}[2]{%
  \ra@key{#2}%
  \ifcsdef{ra@#1@#2}{}{\ClassError{recoursadmin}{Unknown #1}{Check the document settings.}}}
\newcommand{\DeclarerDossier}[3]{%
  \ra@key{#1}\ra@choice{regime}{#3}%
  \ifcsdef{ra@mode@#1}{\ClassError{recoursadmin}{Duplicate dossier}{Use another key.}}{}%
  \csgdef{ra@num@#1}{#2}\csgdef{ra@mode@#1}{#3}}
\newcommand{\ChoisirDossier}[1]{%
  \ra@choice{mode}{#1}%
  \csletcs{ra@numero}{ra@num@#1}\csletcs{ra@mode}{ra@mode@#1}}
\newcommand{\NatureActe}[1]{\ra@choice{acte}{#1}\gdef\ra@nature{#1}}
\newcommand{\ModeRefere}[1]{%
  \ra@choice{regime}{#1}%
  \ifcsempty{ra@article@#1}{\ClassError{recoursadmin}{Expected a refere}{Select a summary proceeding.}}{}%
  \gdef\ra@mode{#1}}
\newcommand{\ModeFond}{\gdef\ra@mode{fond}}
\newcommand{\ModeREP}{\gdef\ra@mode{rep}}
\newcommand{\ModePleinContentieux}{\gdef\ra@mode{plein-contentieux}}
\newcommand{\ModeAutre}{\gdef\ra@mode{autre}}
\newcommand{\TypeMemoire}[1]{\ra@choice{memoire}{#1}\gdef\ra@typememoire{#1}}
\newcommand{\NumeroMemoire}[1]{\ra@numeric{#1}\gdef\ra@nummemoire{#1}}
\newcommand{\SousTitreDocument}[1]{\gdef\ra@soustitre{#1}}
\newcommand{\TitreDocumentLibre}[1]{\gdef\ra@titrelibre{#1}}
\newcommand{\ObjetActe}[1]{\gdef\ra@objet{#1}}
\newcommand{\DateDepot}[1]{\gdef\ra@date{#1}}
\newcommand{\VilleSignature}[1]{\gdef\ra@ville{#1}}
\newcommand{\DestinataireCourrier}[1]{\gdef\ra@recipient{#1}}
\newcommand{\QualificationEntete}[1]{\gdef\ra@qualifentete{#1}}
\newcommand{\AideJuridictionnelle}[1]{\gdef\ra@aide{#1}}
\newcommand{\InstancesLiees}[1]{\gdef\ra@instancesliees{#1}}
\newcommand{\Mediation}[1]{\gdef\ra@mediation{#1}}
\newcommand{\SignalementInstruction}[1]{\gdef\ra@signalement{#1}}

% Activer uniquement si un memoire complementaire est effectivement annonce.
\newcommand{\RequeteSommaire}{\RARequeteSommairetrue}
\newcommand{\RequeteNonSommaire}{\RARequeteSommairefalse}
% Le rappel procedural dans le cartouche est facultatif : deja dans l'entete.
\newcommand{\AfficherSousTitreProcedural}{\RASousTitreProceduraltrue}
\newcommand{\MasquerSousTitreProcedural}{\RASousTitreProceduralfalse}

\newcommand{\Requerant}{\ra@nom}
\newcommand{\Defendeur}{\ra@defendeur}
\newcommand{\NumeroDossier}{\ra@numero}
\newcommand{\Juridiction}{\ra@juridiction}
\newcommand{\DateDocument}{\ra@date}
\newcommand{\NumeroDossierAffiche}{%
  \ifdefstring{\ra@mode}{autre}{}{%
    \ifdefempty{\ra@numero}{instance non encore enregistrée}{\no~\ra@numero}%
  }%
}

\newcommand{\ra@nomregime}{\csuse{ra@regime@\ra@mode}}
\newcommand{\ra@fondement}{%
  \ra@nomregime
  \ifcsempty{ra@article@\ra@mode}{}{ -- article \csuse{ra@article@\ra@mode} du code de justice administrative}}
\newcommand{\ra@titrebas}{%
  \csuse{ra@acte@\ra@nature}%
  \ifdefstring{\ra@nature}{memoire}{\ifdefempty{\ra@nummemoire}{}{~\no~\ra@nummemoire}}{}}
\newcommand{\ra@titre}{%
  \ifdefempty{\ra@titrelibre}{\MakeUppercase{\csuse{ra@acte@\ra@nature}}%
    \ifdefstring{\ra@nature}{memoire}{\ifdefempty{\ra@nummemoire}{}{~\No~\ra@nummemoire}}{}}{\MakeUppercase{\ra@titrelibre}}}
\newcommand{\ra@surtitre}{%
  \ifdefstring{\ra@nature}{requete}{\ra@juridiction}{\ra@nomregime}}
\newcommand{\ra@piedauto}{%
  \parbox[t]{.83\textwidth}{\raggedright
    \ra@titrebas%
    \ifdefstring{\ra@mode}{autre}{}{%
      \ifdefempty{\ra@numero}{}{ dans l'affaire~\no~\ra@numero}}%
    \ifdefempty{\ra@juridictioncourte}{}{\space--\space\ra@juridictioncourte}}}
\newcommand{\ra@position}{}
\newcommand{\ra@signataire}{}
\newcommand{\ra@pour}{}
\newcommand{\ra@contre}{}
\newcommand{\DecisionAttaquee}[1]{\ra@required{#1}\gdef\ra@decision{#1}}
\newcommand{\Signataire}[1]{\ra@required{#1}\gdef\ra@signataire{#1}}
\ExplSyntaxOn
\NewDocumentCommand{\PositionAuteur}{m}
  {\ra@check{\A(requerant|defendeur)\Z}{#1}\gdef\ra@position{#1}}
% The offline T1 subset has no TS1 companion. Use the same Utopia face in 8r.
\IfFileExists{futr8r.tfm}
 {\font\ra@pucefont=futr8r~at~8pt\relax
  \newcommand{\ra@puce}{{\ra@pucefont\char149}}}
 {\newcommand{\ra@puce}{\textbullet}}
\seq_new:N \g_ra_pour_seq
\seq_new:N \g_ra_contre_seq
\NewDocumentCommand{\AjouterParties}{m +m}
  {
    \ra@check{\A(pour|contre)\Z}{#1}\ra@required{#2}
    \seq_set_split:Nnn \l_tmpa_seq {\par} {#2}
    \seq_map_inline:Nn \l_tmpa_seq
      {\ra@required{##1}\seq_gput_right:cn {g_ra_#1_seq} {##1\par}}
  }
\NewDocumentCommand{\AjouterPartie}{mmmmm}
  {
    \ra@check{\A(pour|contre)\Z}{#1}\ra@required{#2}\ra@required{#3}
    \seq_gput_right:cn {g_ra_#1_seq}{\ra@partie{#2}{#3}{#4}{#5}}
  }
\cs_new_protected:Npn \ra_party_list:nnn #1#2#3
 {
  \seq_set_eq:Nc \l_tmpa_seq {g_ra_#1_seq}
  \ifdefempty{#2}{}{\seq_put_left:Nn \l_tmpa_seq {#3}}
  \int_compare:nNnTF {\seq_count:N\l_tmpa_seq}>{1}
   {
    \par\nointerlineskip\vspace{-\ht\strutbox}
    \begin{itemize}[label={\raisebox{.08ex}[0pt][0pt]{\color{MetaTexte}\ra@puce}},leftmargin=1.1em,nosep,itemsep=.15em]
      \seq_map_inline:Nn \l_tmpa_seq {\item{}\strut##1}
    \end{itemize}
   }
   {\seq_use:Nn \l_tmpa_seq {}}
 }
\cs_new_eq:NN \ra@liste \ra_party_list:nnn
\ExplSyntaxOff
\newcommand{\ra@partie}[4]{%
  \textbf{#1}\ifstrequal{#2}{partie défenderesse}{}{, #2}\ifblank{#3}{}{, #3}\ifblank{#4}{}{, #4}.\par}
\newcommand{\ra@demandeur}{%
  \ifdefempty{\ra@nom}{}{%
    \textbf{\ifdefempty{\ra@civilite}{}{\ra@civilite{} }\ra@nom}%
    \ifdefempty{\ra@qualite}{}{, \ra@qualite}%
    \ifdefstring{\ra@nature}{requete}{%
      \ifdefempty{\ra@adresse}{}{, \ra@adresse}%
      \ifdefempty{\ra@email}{}{, courriel : \ra@email}}{}.\par}}
\newcommand{\ra@adversaire}{%
  \ifdefempty{\ra@defendeur}{}{%
    \textbf{\ra@defendeur}%
    \ifdefempty{\ra@definitiondefendeur}{}{%
      \ifdefstring{\ra@definitiondefendeur}{partie défenderesse}{}{, \ra@definitiondefendeur}}%
    \ifdefstring{\ra@nature}{requete}{\ifdefempty{\ra@siege}{}{, \ra@siege}}{}%
    \ifdefempty{\ra@representation}{}{, \ra@representation}.\par}}
% Public, literal metadata only. Never expand a case, profile or vault macro.
\newcommand{\ra@titrePDF}{}
\newcommand{\ra@sujetPDF}{}
\newcommand{\ra@motsclesPDF}{Droit administratif}
\ExplSyntaxOn
\cs_new_protected:Npn \ra_public_metadata:Nn #1#2
 {
  \ra@check{\A [A-Za-z0-9À-ÖØ-öø-ÿŒœ\s.,:;()'’\-]{1,256}\Z}{#2}
  \cs_gset:Npn #1 {#2}
 }
\NewDocumentCommand{\TitrePDF}{m}{\ra_public_metadata:Nn \ra@titrePDF {#1}}
\NewDocumentCommand{\SujetPDF}{m}{\ra_public_metadata:Nn \ra@sujetPDF {#1}}
\NewDocumentCommand{\MotsClesPDF}{m}{\ra_public_metadata:Nn \ra@motsclesPDF {#1}}
\ExplSyntaxOff
\hypersetup{pdfdisplaydoctitle=true}
\AtBeginDocument{%
  \ifdefempty{\ra@position}{%
    \def\ra@position{requerant}%
    \ifdefstring{\ra@nature}{memoire}{%
      \ifdefstring{\ra@typememoire}{defense}{\def\ra@position{defendeur}}{}%
      \ifdefstring{\ra@typememoire}{duplique}{\def\ra@position{defendeur}}{}}{}}{}%
  \ifdefempty{\ra@signataire}{%
    \ifdefstring{\ra@position}{defendeur}{\let\ra@signataire\ra@defendeur}{\let\ra@signataire\ra@nom}}{}%
  \ifdefstring{\ra@mode}{autre}{\csdef{ra@acte@courrier}{Correspondance}}{}%
  \ifRARequeteSommaire
    \ifdefstring{\ra@nature}{requete}{\csdef{ra@acte@requete}{Requête sommaire}}{}%
  \fi
  \ifdefempty{\ra@titrePDF}{\csletcs{ra@titrePDF}{ra@acte@\ra@nature}}{}%
  \ifdefempty{\ra@sujetPDF}{\csletcs{ra@sujetPDF}{ra@regime@\ra@mode}}{}%
  \hypersetup{pdftitle={\ra@titrePDF},pdfauthor={},
    pdfsubject={\ra@sujetPDF},pdfkeywords={\ra@motsclesPDF}}%
  \ifoot*{\ra@piedauto}%
}
\makeatother

\clearpairofpagestyles
\KOMAoptions{footsepline=.30pt}
\setkomafont{pageheadfoot}{\normalfont\footnotesize\color{MetaTexte}}
\setkomafont{pagefoot}{\normalfont\footnotesize\color{MetaTexte}}
\setkomafont{footsepline}{\color{Filet}}
\ofoot*{{\normalfont\color{TitreTexte}\pagemark}\textcolor{MetaTexte}{/}\pageref*{LastPage}}
\pagestyle{scrheadings}

\makeatletter
% Cartouche conserve : fond gris, filet fin, titre centre en capitales.
\newcommand{\ra@cartouchetitre}{%
  \par\addvspace{.65\baselineskip}%
  \begingroup\parfillskip=0pt plus 1fil\noindent\makebox[\linewidth][c]{%
    \begingroup\setlength{\fboxsep}{8pt}\setlength{\fboxrule}{.4pt}%
    \fcolorbox{Filet}{FondTitre}{\parbox{.84\linewidth}{%
      \centering\color{TitreTexte}%
      {\bfseries\large\ra@titre\par}%
      \ifRASousTitreProcedural
        \ifdefempty{\ra@titrelibre}{%
          \ifdefstring{\ra@nature}{requete}{\vspace{.26em}{\bfseries\normalsize\ra@surtitre\par}}{%
          \ifdefstring{\ra@nature}{memoire}{\vspace{.26em}{\bfseries\normalsize\ra@surtitre\par}}{}}}{}%
      \fi
      \ifdefempty{\ra@soustitre}{}{%
        \vspace{.32em}{\bfseries\normalsize\ra@soustitre\par}}%
    }}\endgroup}%
  \par\endgroup\addvspace{.65\baselineskip}%
}
% Grille de premiere page, sans bordures visibles. Les adresses restent
% entieres dans une requete introductive; elles ne sont pas inventees.
\newlength{\ra@labelwidth}
\setlength{\ra@labelwidth}{25mm}
\newcommand{\ra@champ}[2]{%
  \par\addvspace{.36\baselineskip}\begingroup\parfillskip=0pt plus 1fil\noindent
  \hbox to \linewidth{%
    \vtop{\hsize=\ra@labelwidth\parindent=0pt\parskip=0pt\raggedright
      \noindent{\normalsize\bfseries\color{TitreTexte}#1}\par}%
    \hfil
    \vtop{\hsize=\dimexpr\linewidth-\ra@labelwidth-3mm\relax
      \linewidth=\hsize\parindent=0pt\parskip=0pt\raggedright
      \noindent#2\par}%
  }\par\endgroup}
\newcommand{\ra@pourcontre}{%
  \ra@champ{POUR :}{%
  \ifdefstring{\ra@position}{defendeur}{\ra@liste{pour}{\ra@defendeur}{\ra@adversaire}}{\ra@liste{pour}{\ra@nom}{\ra@demandeur}}}
  \ra@champ{CONTRE :}{%
  \ifdefstring{\ra@position}{defendeur}{\ra@liste{contre}{\ra@nom}{\ra@demandeur}}{\ra@liste{contre}{\ra@defendeur}{\ra@adversaire}}}}
\newcommand{\ra@catdossier}{%
  \ifcsempty{ra@article@\ra@mode}{%
    \ifboolexpr{test {\ifdefstring{\ra@mode}{fond}} or
               test {\ifdefstring{\ra@mode}{rep}} or
               test {\ifdefstring{\ra@mode}{plein-contentieux}}}%
      {Fond}{\ra@nomregime}}{Référé}}
\newcommand{\ra@ligneinstance}{%
  \ifdefempty{\ra@numero}{%
    \ifdefempty{\ra@qualifentete}{\ra@fondement}{\ra@qualifentete}%
  }{%
    Dossier \no~\ra@numero
    \ifdefstring{\ra@mode}{autre}{}{~(\ra@catdossier)}%
    \ifdefempty{\ra@qualifentete}{%
      \ifcsempty{ra@article@\ra@mode}{}{%
        \par Article \csuse{ra@article@\ra@mode} du code de justice administrative}%
    }{\par\ra@qualifentete}%
  }}
\newcommand{\ra@mention}[2]{\ifdefempty{#2}{}{\ra@champ{#1}{#2}}}
% The offline Fourier bundle may omit the small-cap metric. In that case
% reduce only lowercase runs, preserving initials, acronyms and punctuation.
\ExplSyntaxOn
\cs_new_protected:Npn \ra_small_caps:n #1
  { {\fontsize{8.8}{11}\selectfont\MakeUppercase{#1}} }
\cs_new_protected:Npn \ra@courtcaption
  {
    \tl_set_eq:NN \l_tmpa_tl \ra@juridiction
    \regex_replace_all:nnN { ([a-zà-öø-ÿœ]+) }
      { \c{ra_small_caps:n}\cB\{\1\cE\} } \l_tmpa_tl
    \tl_use:N \l_tmpa_tl
  }
\ExplSyntaxOff
\IfFileExists{futrc8t.tfm}{\renewcommand{\ra@courtcaption}{\scshape\ra@juridiction}}{}
% The caption always follows the procedural roles, even in a defence.
% Only explicit short names are printed here. Keep service details below.
\newcommand{\ra@demandeurcourt}{}
\newcommand{\ra@defendeurcourt}{}
\newcommand{\PartiesEntete}[2]{%
  \gdef\ra@demandeurcourt{#1}\gdef\ra@defendeurcourt{#2}}
\newcommand{\EnteteContentieux}{%
  \par\noindent\begingroup\raggedright\normalsize\setlength{\parskip}{0pt}%
  \ifdefempty{\ra@demandeurcourt}{\let\ra@demandeurcourt\ra@nom}{}%
  \ifdefempty{\ra@defendeurcourt}{\let\ra@defendeurcourt\ra@defendeur}{}%
  {\normalfont\color{IdentificationTexte}\ra@courtcaption\par}%
  \ifboolexpr{test {\ifdefempty{\ra@demandeurcourt}} or test {\ifdefempty{\ra@defendeurcourt}}}{}{%
    \vspace{.42em}{\bfseries\color{TitreTexte}\ra@demandeurcourt\par}%
    {\normalfont\color{IdentificationTexte}c/ \ra@defendeurcourt\par}}%
  \vspace{.42em}{\normalfont\color{MetaTexte}\ra@ligneinstance\par}%
  \endgroup
  \ifdefstring{\ra@nature}{bordereau}{%
    \ifdefempty{\ra@soustitre}{}{\ra@soustitre\par}}{\ra@cartouchetitre}%
  \ra@pourcontre
  \ifdefempty{\ra@objet}{\ra@mention{OBJET :}{\ra@decision}}{\ra@mention{OBJET :}{\ra@objet}}%
\ra@mention{Aide jur.}{\ra@aide}%
  \ra@mention{Instances liées}{\ra@instancesliees}%
  \ra@mention{Médiation}{\ra@mediation}%
  \ra@mention{Instruction}{\ra@signalement}%
  \ifRARequeteSommaire\ifdefstring{\ra@nature}{requete}{\ra@champ{Suite}{Un mémoire complémentaire sera produit.}}{}\fi
  \par\addvspace{.75\baselineskip}%
}

\newcommand{\ra@afficherenteteinst}{%
  \begin{minipage}[t]{.58\textwidth}
    \raggedright
    \ifdefempty{\ra@logo}{}{%
      \raisebox{-.35\height}{\includegraphics[height=3cm]{\ra@logo}}\enskip
    }%
    \ifdefempty{\ra@textelogo}{}{%
      \begin{minipage}[c]{.65\textwidth}
        {\fontelogo\large\color{TitreTexte}\ra@textelogo}%
      \end{minipage}%
    }%
    \par\smallskip%
    \ifdefempty{\ra@direction}{}{%
      {\bfseries\color{TitreTexte}\ra@direction}\par\vspace{.6em}%
    }%
    {\bfseries Dossier suivi par :} \\
    \ifdefempty{\ra@suivipar}{\ra@signataire\ifdefempty{\ra@email}{}{\\ \ra@email}}{\ra@suivipar}%
  \end{minipage}%
}

\newcommand{\EnteteCourrier}{%
 {\small\color{MetaTexte}%
   \ifdefempty{\ra@logo}{%
     \ifdefempty{\ra@textelogo}{%
       \textbf{\color{TitreTexte}\ra@signataire}%
       \ifdefempty{\ra@adresse}{}{\\[-.05em]\ra@adresse}%
       \ifdefempty{\ra@email}{}{\\[-.05em]\ra@email}\par
     }{%
       \ra@afficherenteteinst
     }%
   }{%
     \ra@afficherenteteinst
   }%
 }%
 \vspace{.78cm}%
 \begin{flushright}\begin{minipage}{.49\textwidth}\raggedright
   \ifdefempty{\ra@recipient}{\ra@adressegreffe}{\ra@recipient}%
 \end{minipage}\end{flushright}
 \ifdefempty{\ra@date}{}{\vspace{.20cm}\hfill \ifdefempty{\ra@ville}{}{\ra@ville, }le \ra@date\par}
 \vspace{.66cm}\ra@cartouchetitre\vspace{.34cm}%
 \ifdefstring{\ra@mode}{autre}{}{%
   \textbf{\ra@nomregime{} \NumeroDossierAffiche}%
     {} -- \ra@nom{} c/ \ra@defendeur\par
 }%
 \ifdefempty{\ra@objet}{}{\textbf{Objet :} \ra@objet\par}%
 \vspace{.75em}}

\newcommand{\EnteteDocument}{%
 \ifdefstring{\ra@nature}{courrier}{\EnteteCourrier}{\EnteteContentieux}}

\newcommand{\SalutationCourrier}[1][Madame, Monsieur,]{#1\par\medskip}
\newcommand{\FormuleCourrier}[1][Je vous prie d'agréer, Madame, Monsieur, l'expression de ma considération respectueuse.]{%
 \par\Needspace{10\baselineskip}\medskip #1\par\SignatureCourrier}
\makeatother

\newcommand{\TitrePartie}[1]{\needspace{5\baselineskip}\section{#1}}
\newcommand{\SousTitre}[1]{\par\Needspace{5\baselineskip}\subsection{#1}}
\newcommand{\SousSousTitre}[1]{\par\Needspace{5\baselineskip}\subsubsection{#1}}
\newcommand{\TitreAlinea}[1]{\needspace{3\baselineskip}\paragraph{#1}}
\providecommand{\Titre}[1]{\TitrePartie{#1}}
% Commandes semantiques : aucune section obligatoire ou generee d'office.
\newcommand{\Faits}{\TitrePartie{Faits et procédure}}
\newcommand{\Discussion}{\par\Needspace{10\baselineskip}\TitrePartie{Discussion}}
\newcommand{\Recevabilite}{\SousTitre{Sur la recevabilité}}
\newcommand{\Competence}{\SousTitre{Sur la compétence de la juridiction}}
\newcommand{\LegaliteExterne}{\SousTitre{Sur la légalité externe}}
\newcommand{\LegaliteInterne}{\SousTitre{Sur la légalité interne}}
\NewDocumentCommand{\Moyen}{s m}{\IfBooleanTF{#1}{\SousSousTitre{#2}}{\SousTitre{#2}}}
\NewDocumentCommand{\MoyenNouveau}{s m}{\IfBooleanTF{#1}{\SousSousTitre{Moyen nouveau : #2}}{\SousTitre{Moyen nouveau : #2}}}
\newcommand{\Instruction}{\TitrePartie{Sur les mesures d'instruction}}
\newcommand{\Injonctions}{\TitrePartie{Sur les conclusions à fin d'injonction}}
\newcommand{\FraisInstance}{\TitrePartie{Sur les frais de l'instance}}
\newcommand{\ObjetMemoire}{\TitrePartie{Objet du présent mémoire}}
% Sommaire facultatif, utile surtout pour les ecritures longues; liens PDF internes.
\NewCommandCopy{\raTableOfContentsOriginal}{\tableofcontents}
\RenewDocumentCommand{\tableofcontents}{}{%
  \begingroup\hypersetup{linkcolor=black}\color{black}%
  \raTableOfContentsOriginal\endgroup}
\newcommand{\Sommaire}{\tableofcontents}
% Pour des conclusions finales hierarchisees, utiliser dans ou hors conclusions.
\newcommand{\ConclusionsPrincipales}{\par\addvspace{.45\baselineskip}\noindent\textbf{À titre principal}\par\nobreak}
\newcommand{\ConclusionsSubsidiaires}{\par\addvspace{.45\baselineskip}\noindent\textbf{À titre subsidiaire}\par\nobreak}
\newcommand{\ConclusionsAccessoires}{\par\addvspace{.45\baselineskip}\noindent\textbf{En tout état de cause}\par\nobreak}

\newcounter{paragraphecontentieux}
\newcounter{ra@ancreparagraphe}
\providecommand*{\theHparagraphecontentieux}{}
\renewcommand*{\theHparagraphecontentieux}{\arabic{ra@ancreparagraphe}}
\newif\ifParagraphesNumerotes
\ParagraphesNumerotesfalse
\newcommand{\NumeroterParagraphes}{\ParagraphesNumerotestrue}
\newcommand{\NePasNumeroterParagraphes}{\ParagraphesNumerotesfalse}
\newlength{\LargeurNumeroParagraphe}
\setlength{\LargeurNumeroParagraphe}{2.45em}
% Numéros facultatifs en marge pour préserver les lignes du texte.
% Commande manuelle conservee; aucun compteur ne depend des titres.
\newcommand{\ParagrapheNumerote}{%
  \par%
  \ifParagraphesNumerotes
    \stepcounter{ra@ancreparagraphe}\refstepcounter{paragraphecontentieux}%
    \noindent\llap{\normalfont\mdseries\color{MetaTexte}\arabic{paragraphecontentieux}.\enspace}%
    \ignorespaces
  \else\noindent\ignorespaces\fi}
\newcommand{\ReinitialiserParagraphes}{\setcounter{paragraphecontentieux}{0}}
\newcommand{\RefParagraphe}[1]{\hyperref[#1]{§~\ref*{#1}}}
% Ornements facultatifs : marquent une transition, sans numérotation.
\newcommand{\Asterisme}{%
  \par\needspace{3\baselineskip}\addvspace{.70\baselineskip}%
  {\centering\color{MetaTexte}\small
    *\par\nobreak\vspace{-.45\baselineskip}*\hspace{1.2em}*\par}%
  \nobreak\addvspace{.60\baselineskip}}
\newcommand{\Fleuron}{%
  \par\needspace{3\baselineskip}\addvspace{.65\baselineskip}%
  {\centering\color{MetaTexte}\small
    \IfFileExists{ufuts.fd}{\aldine}{*\quad*\quad*}\par}%
  \nobreak\addvspace{.60\baselineskip}}

\newif\ifRecoursCitationAttribution
\RenewDocumentEnvironment{quote}{o +b}{%
  \par\addvspace{.65\baselineskip}%
  \begin{addmargin}[1.15em]{1.15em}%
  \noindent\begingroup\small\itshape\color{TitreTexte}%
  \enquote{#2}\par\endgroup
  \IfNoValueF{#1}{%
    \par\smallskip\noindent\hfill
    \begin{minipage}{.94\linewidth}\raggedleft\footnotesize\normalfont
      \color{MetaTexte}\RecoursCitationAttributiontrue#1\end{minipage}\par}%
  \end{addmargin}%
  \par\addvspace{.38\baselineskip}%
}{}
\NewDocumentEnvironment{citationjuridique}{o +b}{%
  \IfNoValueTF{#1}{\begin{quote}#2\end{quote}}%
    {\begin{quote}[{#1}]#2\end{quote}}%
}{}
% Formule finale adaptee au destinataire. Une formule particuliere peut
% etre fournie pour une autre juridiction ou une configuration specifique.
\makeatletter
\newcommand{\ra@formuleconclusions}{}
\newcommand{\FormuleConclusions}[1]{\gdef\ra@formuleconclusions{#1}}
\ExplSyntaxOn
\cs_new_protected:Npn \ra_destinataire_conclusions:
 {
  \tl_set:No \l_tmpa_tl {\ra@juridiction}
  \exp_args:NnV \regex_match:nnTF {\A [Tt]ribunal \s+} \l_tmpa_tl
   {\regex_replace_once:nnN {\A [Tt]ribunal \s+}{}\l_tmpa_tl au~tribunal~\tl_use:N \l_tmpa_tl}
   {
    \exp_args:NnV \regex_match:nnTF {\A [Cc]our \s+} \l_tmpa_tl
     {\regex_replace_once:nnN {\A [Cc]our \s+}{}\l_tmpa_tl à~la~cour~\tl_use:N \l_tmpa_tl}
     {
      \exp_args:NnV \regex_match:nnTF {\A [Cc]onseil \s+} \l_tmpa_tl
       {\regex_replace_once:nnN {\A [Cc]onseil \s+}{}\l_tmpa_tl au~Conseil~\tl_use:N \l_tmpa_tl}
       {à~la~juridiction~saisie}
     }
   }
 }
\cs_new_eq:NN \ra@destinataireconclusions \ra_destinataire_conclusions:
\ExplSyntaxOff
\newcommand{\SousPoint}[1]{\needspace{3\baselineskip}\paragraph{#1}}
\newcommand{\Renvoi}[1]{\hyperref[#1]{\ref*{#1}, p.~\pageref*{#1}}}
\newcommand{\ra@destinataire}{%
  \ifcsempty{ra@article@\ra@mode}{\ra@destinataireconclusions}{au juge des référés}}
\newcommand{\ra@formuleauto}{Il est demandé \ra@destinataire{} de :}
% The original GOL projection can include the preposition in its first item.
% Defer that introduction until the projected list is available.
\newif\ifRAFormuleProduite
\newcommand{\ra@formule}[1]{%
  \RAFormuleProduitetrue\noindent#1\par\nobreak}
\ExplSyntaxOn
\cs_new_protected:Npn \ra@choisirformule
  {\peek_meaning_ignore_spaces:NF \ConclusionsGOL {\ra@formule{\ra@formuleauto}}}
\ExplSyntaxOff
% \ParCesMotifs : titre et formule automatique.
% \ParCesMotifs* : titre seul (visas ou formule deja rediges).
% \ParCesMotifs[Texte] : titre et formule personnalisee pour ce seul appel.
\NewDocumentCommand{\ParCesMotifs}{s o}{%
  \par\Needspace{19\baselineskip}\addvspace{1.25\baselineskip}%
  \phantomsection\addcontentsline{toc}{section}{Par ces motifs}%
  {\centering\large\bfseries\color{TitreTexte}PAR CES MOTIFS\par}%
  \nobreak\vspace{.28\baselineskip}{\color{Filet}\hrule height .45pt}%
  \nobreak\vspace{.5\baselineskip}%
  \RAFormuleProduitefalse
  \IfBooleanF{#1}{%
    \IfNoValueTF{#2}{%
      \ifdefempty{\ra@formuleconclusions}{\ra@choisirformule}{\ra@formule{\ra@formuleconclusions}}%
    }{\ra@formule{#2}}}%
}
\makeatother

\makeatletter
% Opt-in widgets preserve ordinary exports and avoid an unavailable eforms bundle.
\newif\ifGaladrilSignatureFields
\newcommand{\GaladrilEnableSignatureFields}{%
  \ifXeTeX
    \ifGaladrilSignatureFields\else
      \GaladrilSignatureFieldstrue
      \AddToHook{shipout/firstpage}{%
        \special{pdf:obj @galadrilsigfields []}%
        \special{pdf:put @catalog << /AcroForm << /Fields @galadrilsigfields /SigFlags 3 >> >>}}%
    \fi
  \else
    \ClassError{recoursadmin}{Signature fields require XeTeX}{Compile with Tectonic.}%
  \fi}
\@onlypreamble\GaladrilEnableSignatureFields
\ExplSyntaxOn
\prop_new:N \g_ra_signature_slots_prop
\NewDocumentCommand{\GaladrilSignatureSlot}{mmm}
 {
  \ifGaladrilSignatureFields
    \regex_match:nnTF {\A[a-z][a-z0-9\-]{0,55}\Z} {#1}
      {
        \prop_if_in:NnTF \g_ra_signature_slots_prop {#1}
          {\ClassError{recoursadmin}{Duplicate~signature~field}{Use~unique~names.}}
          {
            \prop_gput:Nnn \g_ra_signature_slots_prop {#1} {}
            \leavevmode\hbox_to_wd:nn {#2}
              {
                \vrule width 0pt height #3 depth 0pt
                \special{pdf:ann~@galadrilsig#1~width~\dim_eval:n{#2}~
                  height~\dim_eval:n{#3}~depth~0pt~
                  <</Subtype~/Widget~/FT~/Sig~/T~(galadril:#1)~/F~4~/P~@thispage>>}
                \special{pdf:put~@galadrilsigfields~@galadrilsig#1}
                \hfil
              }
          }
      }
      {\ClassError{recoursadmin}{Invalid~signature~field~name}{Use~lowercase~ASCII,~digits~and~hyphens.}}
  \fi
 }
\ExplSyntaxOff
% Keep the closing lines and the taller widget on the same page.
\newlength{\ra@signatureheight}
\setlength{\ra@signatureheight}{64bp}
\newcommand{\SignatureRequerant}{\ra@signature{claimant}{\ra@nom}}
\newcommand{\SignatureActe}{%
  \ifdefstring{\ra@position}{defendeur}{\ra@signature{respondent}{\ra@signataire}}{\ra@signature{claimant}{\ra@signataire}}}
\newcommand{\ra@signature}[2]{%
 \par\nobreak
 \vbox{%
 \vskip1.45em\relax
 \ifdefempty{\ra@date}{}{\ifdefempty{\ra@ville}{Le}{Fait à \ra@ville{} le} \ra@date.\par}
 \ifGaladrilSignatureFields\else\vspace{1.4cm}\fi\noindent\hfill\begin{minipage}{.42\textwidth}
 \centering
 \ifGaladrilSignatureFields\GaladrilSignatureSlot{#1}{136bp}{\ra@signatureheight}\par\fi
 #2\end{minipage}\par}}
\newcommand{\SignatureCourrier}{%
 \par\addvspace{1.30em}\hfill
 \begin{minipage}{.42\textwidth}\centering
 \ifGaladrilSignatureFields\GaladrilSignatureSlot{sender}{136bp}{\ra@signatureheight}\par\fi
 \ra@signataire\end{minipage}\par}
\makeatother
\makeatletter
\newcommand{\TitreBordereau}[1]{%
 % A standalone inventory already carries its own court and parties heading.
 \ifdefstring{\ra@nature}{bordereau}{}{\clearpage}%
 \phantomsection\label{ra-inventory-start}%
 \begin{center}{\large\bfseries\color{TitreTexte}\MakeUppercase{#1}}\end{center}
 \vspace{-.15em}{\color{Filet}\hrule height .55pt}\vspace{.65em}}

\ExplSyntaxOn
\seq_new:N \g_ra_pieces_seq
\prop_new:N \g_ra_pieces_prop
\prop_new:N \g_ra_pieces_dates_prop
\tl_new:N \g_ra_piece_date_defaut_tl
\int_new:N \g_ra_piece_compteur_int
% La date est celle de production dans l'instance, jamais celle du document.
% Elle est facultative; une date par défaut doit être déclarée expressément.
\NewDocumentCommand{\DateProductionPieces}{m}{\tl_gset:Nn \g_ra_piece_date_defaut_tl {#1}}
\bool_new:N \g_ra_inventory_bool
\cs_new_protected:Npn \ra_declarer_piece:nnn #1#2#3
 {
  \ra@numeric{#1}\ra@required{#2}
  \bool_if:NT \g_ra_inventory_bool
    {\ClassError{recoursadmin}{Inventory~already~printed}{Declare~all~exhibits~before~printing.}}
  \seq_if_empty:NF \g_ra_pieces_seq
    {
      \int_compare:nNnF {#1} = {\g_ra_piece_compteur_int+1}
        {\ClassError{recoursadmin}{Nonconsecutive~exhibit}{Check~order,~duplicates~and~gaps.}}
    }
    \prop_gput:Nnn \g_ra_pieces_prop {#1} {#2}
    \IfNoValueTF{#3}
      {\prop_gput:NnV \g_ra_pieces_dates_prop {#1} \g_ra_piece_date_defaut_tl}
      {\prop_gput:Nnn \g_ra_pieces_dates_prop {#1} {#3}}
    \seq_gput_right:Nn \g_ra_pieces_seq {#1}
    \int_gset:Nn \g_ra_piece_compteur_int {#1}
 }
\NewDocumentCommand{\DeclarerPiece}{m m o}{\ra_declarer_piece:nnn {#1}{#2}{#3}}
\NewDocumentCommand{\AjouterPiece}{m o}
 {\exp_args:Nx \ra_declarer_piece:nnn {\int_eval:n{\g_ra_piece_compteur_int+1}} {#1}{#2}}
\NewDocumentCommand{\DateProductionPiece}{m m}
 {
  \ra@numeric{#1}\ra@required{#2}
  \bool_if:NT \g_ra_inventory_bool
    {\ClassError{recoursadmin}{Inventory~already~printed}{Set~dates~before~printing.}}
  \prop_if_in:NnTF \g_ra_pieces_prop {#1}
    {\prop_gput:Nnn \g_ra_pieces_dates_prop {#1}{#2}}
    {\ClassError{recoursadmin}{Unknown~exhibit}{Declare~the~exhibit~first.}}
 }
\NewExpandableDocumentCommand{\DernierePiece}{}{\int_use:N \g_ra_piece_compteur_int}
\cs_new_protected:Npn \ra_piece_check:n #1
 {
  \prop_if_in:NnF \g_ra_pieces_prop {#1}
    {\ClassError{recoursadmin}{Unknown~exhibit}{Declare~the~exhibit~first.}}
 }
\NewDocumentCommand{\RefPiece}{o m}
 {\exp_args:Nx \ra_piece_check:n {#2}pièce~\no~#2\IfNoValueF{#1}{,~#1}}
\cs_new_protected:Npn \ra_citation_piece:nn #1#2
 {
  \ra_piece_check:n {#1}
  Pièce~\no~#1~:~
  \prop_item:Nn \g_ra_pieces_prop {#1}
  \IfNoValueF{#2}{~(#2)}
 }
\cs_new_protected:Npn \ra_citation_piece_display:nn #1#2
 {
  \ifRecoursCitationAttribution
    \ra_citation_piece:nn {#1}{#2}
  \else
    \par\nobreak\addvspace{.38\baselineskip}\nobreak
    \begingroup\interlinepenalty=10000
      \raggedleft\footnotesize\itshape\color{MetaTexte}
      \ra_citation_piece:nn {#1}{#2}\par
    \endgroup
    \addvspace{.34\baselineskip}
  \fi
 }
\NewDocumentCommand{\CitationPiece}{o m}{\exp_args:Nx \ra_citation_piece_display:nn {#2}{#1}}
\NewCommandCopy{\CitePiece}{\CitationPiece}
\NewCommandCopy{\pieceint}{\CitationPiece}

% The compiler escapes all text. Only the class can select commands.
\seq_new:N \l_ra_rows_seq
\cs_new_protected:Npn \ra_load_piece:w #1.#2\q_stop
 {\DeclarerPiece{#1}{#2}}
% Validate ISO dates even when the caller supplied literal rows directly.
\cs_new_protected:Npn \ra_load_dated_piece:w #1|#2-#3-#4.#5\q_stop
 {
  \int_set:Nn \l_tmpa_int {\clist_item:nn {31,28,31,30,31,30,31,31,30,31,30,31}{#3}}
  \int_compare:nNnT {#3} = {2}
   {
    \bool_if:nT
     {
      \int_compare_p:nNn {\int_mod:nn {#2}{400}} = {0} ||
      ( \int_compare_p:nNn {\int_mod:nn {#2}{4}} = {0} &&
        \int_compare_p:nNn {\int_mod:nn {#2}{100}} > {0} )
     }
     {\int_incr:N \l_tmpa_int}
   }
  \bool_if:nTF
   {\int_compare_p:nNn {#2} = {0} || \int_compare_p:nNn {#4} > {\l_tmpa_int}}
   {\ClassError{recoursadmin}{Invalid~inventory~date}{Check~the~production~date.}}
   {\DeclarerPiece{#1}{#5}[
     \int_compare:nNnTF {#4}={1}{1er}{\int_eval:n{#4}}~
     \clist_item:nn {janvier,février,mars,avril,mai,juin,juillet,août,septembre,octobre,novembre,décembre}{#3}~#2]}
 }
\NewDocumentCommand{\ChargerPiecesGOL}{+m}
 {
  \seq_set_split:Nnn \l_ra_rows_seq {\par} {#1}
  \seq_map_inline:Nn \l_ra_rows_seq
   {
    \tl_if_blank:nF {##1}
     {
      \regex_match:nnTF {\A[1-9][0-9]{0,3}\.} {##1}
       {\ra_load_piece:w ##1\q_stop}
       {
        \regex_match:nnTF {\A[1-9][0-9]{0,3}\|[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])\.} {##1}
         {\ra_load_dated_piece:w ##1\q_stop}
         {\ClassError{recoursadmin}{Invalid~inventory~row}{Check~the~GOL~projection.}}
       }
     }
   }
 }
\cs_new_protected:Npn \ra_prose:n #1
 {
  \ifParagraphesNumerotes
    \regex_match:nnF {\A \|\|[BC]\|} {#1}{\ParagrapheNumerote}
  \fi
  \ra_print_inline:n{#1}\par
 }
\cs_new_protected:Npn \ra_load_fact:w #1|#2\q_stop
 {\needspace{4\baselineskip}\ra_prose:n{#2}\int_compare:nNnT {#1}>{0}{\CitationPiece{#1}}}
\NewDocumentCommand{\ChronologieGOL}{+m}
 {
  \seq_set_split:Nnn \l_ra_rows_seq {\par} {#1}
  \seq_map_inline:Nn \l_ra_rows_seq
   {
    \regex_match:nnTF {\A[0-9]{1,4}\|} {##1}
     {\ra_load_fact:w ##1\q_stop}
     {\ClassError{recoursadmin}{Invalid~timeline~row}{Check~the~GOL~projection.}}
   }
 }
\cs_new_protected:Npn \ra_load_section:w [partie]#1\q_stop
 {\ra@required{#1}\Needspace{9\baselineskip}\SousTitre{#1}}
\cs_new_protected:Npn \ra_load_ground:w [moyen]#1\q_stop
 {\ra@required{#1}\Moyen*{#1}}
\cs_new_protected:Npn \ra_load_new_ground:w [moyen-nouveau]#1\q_stop
 {\ra@required{#1}\MoyenNouveau*{#1}}
% Only the trusted class builds URLs. The input has already been escaped
% as text by the document renderer. Never retokenize a GOL value.
\seq_new:N \l_ra_inline_seq
\tl_new:N \l_ra_print_label_tl
% Replace only unambiguous French number labels, never the possessive "nos".
% Operate on escaped tokens without scanning them back as TeX.
\cs_new_protected:Npn \ra_number_labels:N #1
 {
  \tl_replace_all:Nnn #1 {n°~}{\no\nobreakspace{}}
  \tl_replace_all:Nnn #1 {n°s~}{\nos\nobreakspace{}}
  \tl_if_in:NnT #1 {nos~}
   {\regex_replace_all:nnN {\b (instances|affaires|requêtes|dossiers) \s+ nos \s+ ([0-9])}
     {\1\c{nobreakspace}\c{nos}\c{nobreakspace}\2} #1}
 }
\cs_new_protected:Npn \ra_print_text:n #1
 {
  \tl_set:Nn \l_ra_print_label_tl {#1}
  \ra_number_labels:N \l_ra_print_label_tl
  \tl_use:N \l_ra_print_label_tl
 }
\cs_new_protected:Npn \ra_print_label:n #1
 {
  \tl_set:Nn \l_ra_print_label_tl {#1}
  \ra_number_labels:N \l_ra_print_label_tl
  \clist_map_inline:nn {art.,R.,L.,D.,A.,pt,pts,pt.,pts.}
    {\tl_replace_all:Nnn \l_ra_print_label_tl {##1~}{##1\nobreakspace{}}}
  \tl_use:N \l_ra_print_label_tl
 }
\cs_new_protected:Npn \ra_print_piece:Nnn #1#2#3
 {
  \ra@check{\A[1-9][0-9]{0,3}\Z}{#2}
  \str_if_eq:nnTF {#3}{-}
   {#1{#2}}
   {\ra@check{\A[1-9][0-9]{0,4}(,\s*[1-9][0-9]{0,4})*\Z}{#3}#1[p.\nobreakspace{}#3]{#2}}
 }
\cs_new_protected:Npn \ra_print_ref:w #1|#2|#3\q_stop
 {
  \str_case:nnF {#1}
   {
    {I}{\group_begin:\RecoursCitationAttributiontrue
         \ra_print_piece:Nnn \CitationPiece {#2}{#3}\group_end:}
    {D}{\ra_print_piece:Nnn \CitationPiece {#2}{#3}}
    {P}{\ra_print_piece:Nnn \RefPiece {#2}{#3}}
    {N}{\group_begin:\DeclarerNorme*{#2}{\ra_print_label:n{#3}}\Norme{#2}\group_end:}
    {A}{\group_begin:\DeclarerArret*{#2}{\ra_print_label:n{#3}}\Arret{#2}\group_end:}
   }
   {\ClassError{recoursadmin}{Invalid~reference}{Check~the~projection.}}
 }
\cs_new_protected:Npn \ra_print_evidence_quote:w C|#1|#2|#3\q_stop
 {
  \ra@numeric{#1}
  \str_if_eq:nnTF {#2}{-}
    {\begin{citationjuridique}[{\CitationPiece{#1}}]#3\end{citationjuridique}}
    {
     \ra@check{\A[1-9][0-9]{0,4}\Z}{#2}
     \begin{citationjuridique}[{\CitationPiece[p.\nobreakspace{}#2]{#1}}]#3\end{citationjuridique}
    }
 }
\cs_new_protected:Npn \ra_print_quote:w #1|#2\q_stop
 {
  \str_if_eq:nnTF {#1}{Q}
   {\enquote{#2}}
   {\begin{citationjuridique}#2\end{citationjuridique}}
 }
\cs_new_protected:Npn \ra_print_inline:n #1
 {
  \seq_set_split_keep_spaces:Nnn \l_ra_inline_seq {||} {#1}
  \int_if_even:nT {\seq_count:N \l_ra_inline_seq}
    {\ClassError{recoursadmin}{Incomplete~reference}{Check~the~projection.}}
  \seq_map_indexed_inline:Nn \l_ra_inline_seq
   {
    \int_if_odd:nTF {##1} {\ra_print_text:n{##2}}
     {
      \regex_match:nnTF {\A [QB]\| .+ \Z} {##2}
       {\ra_print_quote:w ##2\q_stop}
       {
        \regex_match:nnTF {\A C\| [0-9]+ \| ([0-9]+|-) \| [^|]+ \Z} {##2}
         {\ra_print_evidence_quote:w ##2\q_stop}
         {
          \regex_match:nnTF {\A [PIDNA]\| [A-Z0-9\-]+ \| [^|]* \Z} {##2}
           {\ra_print_ref:w ##2\q_stop}
           {\ClassError{recoursadmin}{Invalid~reference}{Check~the~projection.}}
         }
       }
     }
   }
 }
\NewDocumentCommand{\DiscussionGOL}{+m}
 {
  \seq_set_split:Nnn \l_ra_rows_seq {\par} {#1}
  \seq_map_inline:Nn \l_ra_rows_seq
   {
    \str_case:nnF {##1}
     {
      {[jonction]}{\SousTitre{Sur~la~jonction~des~instances}}
      {[recevabilite]}{\Recevabilite}
      {[competence]}{\Competence}
      {[instruction]}{\Instruction}
      {[injonctions]}{\Injonctions}
      {[frais]}{\FraisInstance}
      {[externe]}{\LegaliteExterne}
      {[interne]}{\LegaliteInterne}
      {[accessoires]}{\SousTitre{Sur~les~conclusions~accessoires}}
     }
     {
      \regex_match:nnTF {\A\[moyen\]} {##1}
       {\ra_load_ground:w ##1\q_stop}
       {
        \regex_match:nnTF {\A\[moyen-nouveau\]} {##1}
         {\ra_load_new_ground:w ##1\q_stop}
         {\regex_match:nnTF {\A\[partie\]} {##1}
           {\ra_load_section:w ##1\q_stop}
           {\ra_prose:n{##1}}}
       }
     }
   }
 }

% The author supplies the introductory preposition or a bare infinitive.
% Never rephrase multi-sentence requests or expand escaped party text.
\bool_new:N \l_ra_bare_requests_bool
\cs_new_protected:Npn \ra_request:n #1
 {
  \bool_if:NTF \l_ra_bare_requests_bool
   {
    \regex_match:nnTF {\A[AEÉIOUaeéiou]} {#1}{d’}{de~}
    \text_lowercase:n{\tl_head:n{#1}}\tl_set:Nx \l_tmpa_tl {\tl_tail:n{#1}}\exp_args:NV \ra_print_text:n \l_tmpa_tl
   }
   {\ra_print_text:n{#1}}
 }
\NewDocumentCommand{\ConclusionsGOL}{+m}
 {
  \bool_set_false:N \l_ra_bare_requests_bool
  \ifRAFormuleProduite\else
    \regex_match:nnTF {\A\s*([Dd]e\s|[Dd]['’])} {#1}
      {\ra@formule{Il~est~demandé~\ra@destinataire{}~:}}
      {
       \regex_match:nnTF {\A[A-ZÉÀa-zéà][a-zà-ÿ]+(er|ir|re|oir)\s} {#1}
        {\bool_set_true:N\l_ra_bare_requests_bool
         \ra@formule{Il~est~demandé~\ra@destinataire{}~:}}
        {\ra@formule{\ra@formuleauto}}
      }
  \fi
  \seq_set_split:Nnn \l_ra_rows_seq {\par} {#1}
  % Keep the last request with the closing block while allowing long lists to split.
  \begin{conclusions}[beginpenalty=10000,endpenalty=10000,midpenalty=500]
    \interlinepenalty=5000\relax
    \seq_map_inline:Nn \l_ra_rows_seq
      {\ra@required{##1}\item {\ra_request:n{##1}}}
  \end{conclusions}
 }

% Bordereau classique, sans tableau. Le classement numerique reste prioritaire.
% Un changement de date ouvre un nouveau bloc, meme si la date reparait ensuite.
\tl_new:N \l_ra_bord_date_tl
\tl_new:N \l_ra_bord_date_prec_tl
\bool_new:N \l_ra_bord_dates_bool
\bool_new:N \l_ra_bord_premier_bool
\dim_new:N \l_ra_bord_label_dim
\dim_new:N \l_ra_bord_retrait_dim
\cs_new_protected:Npn \ra_bord_entete_date:
 {
  \par\addvspace{.75\baselineskip}\needspace{4\baselineskip}
  \noindent\textbf{\tl_if_blank:VTF \l_ra_bord_date_tl
    {Date~de~production~non~renseignée}
    {Produit~le~\tl_use:N \l_ra_bord_date_tl}}\par\nobreak
  \smallskip\nobreak
 }
\cs_new_protected:Npn \ra_piece_ligne:n #1
 {
  \prop_get:NnN \g_ra_pieces_dates_prop {#1} \l_ra_bord_date_tl
  \bool_if:NT \l_ra_bord_dates_bool
   {
    \bool_if:NTF \l_ra_bord_premier_bool
     {\ra_bord_entete_date:}
     {\tl_if_eq:NNF \l_ra_bord_date_tl \l_ra_bord_date_prec_tl {\ra_bord_entete_date:}}
    \tl_set_eq:NN \l_ra_bord_date_prec_tl \l_ra_bord_date_tl
    \bool_set_false:N \l_ra_bord_premier_bool
   }
  \par\needspace{2\baselineskip}
  \hangindent=\l_ra_bord_retrait_dim\hangafter=1\relax
  \noindent
  \makebox[\l_ra_bord_label_dim][r]{\textbf{Pièce~\no~#1~:}}%
  \hspace{.25cm}\prop_item:Nn \g_ra_pieces_prop {#1}\par
 }
\NewDocumentCommand{\BordereauPieces}{o}
 {
  \bool_if:NT \g_ra_inventory_bool
    {\ClassError{recoursadmin}{Duplicate~inventory}{Print~the~inventory~only~once.}}
  \bool_gset_true:N \g_ra_inventory_bool
  \TitreBordereau{\IfNoValueTF{#1}{Bordereau~des~pièces~:}{#1}}
  \seq_if_empty:NTF \g_ra_pieces_seq
   {Aucune~pièce~déclarée~dans~cette~écriture.}
   {
    \group_begin:
    \normalfont\normalsize\setlength{\parskip}{.38em}
    \seq_sort:Nn \g_ra_pieces_seq
      {\int_compare:nNnTF {##1} > {##2}{\sort_return_swapped:}{\sort_return_same:}}
    \bool_set_false:N \l_ra_bord_dates_bool
    \seq_map_inline:Nn \g_ra_pieces_seq
      {\prop_get:NnN \g_ra_pieces_dates_prop {##1} \l_tmpa_tl
       \tl_if_blank:VF \l_tmpa_tl {\bool_set_true:N \l_ra_bord_dates_bool}}
    \bool_set_true:N \l_ra_bord_premier_bool
    \dim_set:Nn \l_ra_bord_label_dim {2.20cm}
    \hbox_set:Nn \l_tmpa_box {\textbf{Pièce~\no~\int_use:N \g_ra_piece_compteur_int~:}}
    \dim_compare:nNnT {\box_wd:N \l_tmpa_box} > {\l_ra_bord_label_dim}
      {\dim_set:Nn \l_ra_bord_label_dim {\box_wd:N \l_tmpa_box}}
    \dim_set:Nn \l_ra_bord_retrait_dim {\l_ra_bord_label_dim+.25cm}
    \seq_map_indexed_inline:Nn \g_ra_pieces_seq
     {
      \int_compare:nNnT {##1} = {\seq_count:N \g_ra_pieces_seq - 2}
       {\par\Needspace{7\baselineskip}}
      \ra_piece_ligne:n {##2}
     }
    \group_end:
   }
 }

% Citations remain explicit. Catalogue identifiers build canonical links only.
\prop_new:N \g_ra_normes_prop
% The starred declarations consume a verified identifier and an escaped
% label. They are local so a coordinated citation may abbreviate its label.
\NewDocumentCommand{\DeclarerNorme}{s}
 {\IfBooleanTF{#1}{\ra_gol_norm:nn}{\ra_named_norm:}}
\cs_new_protected:Npn \ra_gol_norm:nn #1#2
 {
  \ra@check{\A LEGIARTI[0-9]{12}\Z}{#1}\ra@required{#2}
  \prop_if_in:NnT \g_ra_normes_prop {#1}
    {\ClassError{recoursadmin}{Duplicate~norm}{Use~a~unique~key.}}
  \prop_put:Nnn \g_ra_normes_prop {#1}
    {{\color{LienJurisprudence}\exp_args:Nx \href{https\c_colon_str //www.legifrance.gouv.fr/codes/article_lc/#1}{#2}}}
 }
\NewDocumentCommand{\ra_named_norm:}{mmm O{}}
 {
  \ra@key{#1}\ra@required{#2}\ra@required{#3}
  \prop_if_in:NnT \g_ra_normes_prop {#1}
    {\ClassError{recoursadmin}{Duplicate~norm}{Use~a~unique~key.}}
  \tl_if_empty:nTF {#4}
    {\prop_gput:Nnn \g_ra_normes_prop {#1}{article~#2~du~#3}}
    {
      \ra@check{\A LEGIARTI[0-9]{12}\Z}{#4}
      \prop_gput:Nnn \g_ra_normes_prop {#1}
        {{\color{LienJurisprudence}\exp_args:Nx \href{https\c_colon_str //www.legifrance.gouv.fr/codes/article_lc/#4}{article~#2}}~du~#3}
    }
 }
\NewDocumentCommand{\Norme}{m}
 {
   \prop_if_in:NnTF \g_ra_normes_prop {#1}
     {\prop_item:Nn \g_ra_normes_prop {#1}}
     {\ClassError{recoursadmin}{Unknown~norm}{Declare~the~norm~first.}}
 }

\prop_new:N \g_ra_arrets_prop
\bool_new:N \g_ra_arrets_liens_bool
\bool_gset_true:N \g_ra_arrets_liens_bool
\NewDocumentCommand{\DesactiverLiensJurisprudence}{}{\bool_gset_false:N \g_ra_arrets_liens_bool}
\NewDocumentCommand{\ActiverLiensJurisprudence}{}{\bool_gset_true:N \g_ra_arrets_liens_bool}
\tl_new:N \l_ra_arret_titre_tl
\tl_new:N \l_ra_arret_ecli_tl
\tl_new:N \l_ra_arret_url_tl
\tl_new:N \l_ra_arret_id_tl
\tl_new:N \l_ra_arret_opendata_tl
\tl_new:N \l_ra_arret_type_tl
\tl_new:N \l_ra_arret_fonds_tl
\tl_new:N \l_ra_arret_destination_tl
\cs_generate_variant:Nn \regex_match:nnTF {nV}
\keys_define:nn {ra/arret}
 {
   titre .tl_set:N = \l_ra_arret_titre_tl,
   ecli .tl_set:N = \l_ra_arret_ecli_tl,
   url .tl_set:N = \l_ra_arret_url_tl,
   legifrance .tl_set:N = \l_ra_arret_id_tl,
   % Chemin relatif : TA38/ORTA_2509827_20251203.xml
   % OU adresse complete : https://opendata.justice-administrative.fr/...
   opendata .tl_set:N = \l_ra_arret_opendata_tl,
   % Pour CJUE / Tribunal de l'UE : "aff." et ECLI dans la citation.
   type .choice:,
   type / administratif .code:n = {\tl_set:Nn \l_ra_arret_type_tl {administratif}},
   type / ue .code:n = {\tl_set:Nn \l_ra_arret_type_tl {ue}},
   fonds .choice:,
   fonds / ceta .code:n = {\tl_set:Nn \l_ra_arret_fonds_tl {ceta}},
   fonds / juri .code:n = {\tl_set:Nn \l_ra_arret_fonds_tl {juri}},
 }
\prg_new_conditional:Npnn \ra_case_known:n #1 {T,TF}
 {
  \bool_lazy_or:nnTF
   {\prop_if_in_p:Nn \g_ra_arrets_prop {#1/juridiction}}
   {\prop_if_in_p:Nn \g_ra_arrets_prop {#1/label}}
   {\prg_return_true:}{\prg_return_false:}
 }
\cs_new_protected:Npn \ra_arret_enregistrer:nnnnn #1#2#3#4#5
 {
  \ra_case_known:nTF {#1}
   {\ClassError{recoursadmin}{Arret~`#1'~deja~declare}{Chaque~cle~doit~etre~unique.}}
   {
    \tl_clear:N \l_ra_arret_titre_tl
    \tl_clear:N \l_ra_arret_ecli_tl
    \tl_clear:N \l_ra_arret_url_tl
    \tl_clear:N \l_ra_arret_id_tl
    \tl_clear:N \l_ra_arret_opendata_tl
    \tl_set:Nn \l_ra_arret_type_tl {administratif}
    \tl_set:Nn \l_ra_arret_fonds_tl {ceta}
    \ra@key{#1}\ra@required{#2}\ra@required{#3}\ra@required{#4}
    \keys_set:nn {ra/arret} {#5}
    \tl_if_empty:NF \l_ra_arret_ecli_tl
      {\exp_args:NnV \ra@check {\A ECLI:[A-Z]{2}:[A-Z0-9.]+:[0-9]{4}:[A-Z0-9.]{1,25}\Z} \l_ra_arret_ecli_tl}
    \tl_if_empty:NF \l_ra_arret_url_tl
      {
        \exp_args:NnV \ra@check {\A https://[A-Za-z0-9.\-]+/[A-Za-z0-9./_:\-?=&]+\Z} \l_ra_arret_url_tl
        \tl_if_empty:NF \l_ra_arret_id_tl
          {\ClassError{recoursadmin}{Ambiguous~link}{Choose~url~or~legifrance.}}
      }
    \tl_if_empty:NF \l_ra_arret_id_tl
      {
        \str_if_eq:VnTF \l_ra_arret_fonds_tl {ceta}
          {\exp_args:NnV \ra@check {\A CETATEXT[0-9]{12}\Z} \l_ra_arret_id_tl}
          {\exp_args:NnV \ra@check {\A JURITEXT[0-9]{12}\Z} \l_ra_arret_id_tl}
      }
    \tl_if_empty:NF \l_ra_arret_opendata_tl
      {
        \exp_args:NnV \ra@check {\A(https://opendata\.justice-administrative\.fr/recherche/shareFile/)?[A-Za-z0-9_\-]+/[A-Za-z0-9_\-]+\.xml\Z} \l_ra_arret_opendata_tl
        \tl_if_empty:NF \l_ra_arret_url_tl
          {\ClassError{recoursadmin}{Ambiguous~link}{Choose~one~link.}}
        \tl_if_empty:NF \l_ra_arret_id_tl
          {\ClassError{recoursadmin}{Ambiguous~link}{Choose~one~link.}}
      }
    \prop_gput:Nnn \g_ra_arrets_prop {#1/juridiction} {#2}
    \prop_gput:Nnn \g_ra_arrets_prop {#1/date} {#3}
    \prop_gput:Nnn \g_ra_arrets_prop {#1/numero} {#4}
    \prop_gput:NnV \g_ra_arrets_prop {#1/titre} \l_ra_arret_titre_tl
    \prop_gput:NnV \g_ra_arrets_prop {#1/ecli} \l_ra_arret_ecli_tl
    \prop_gput:NnV \g_ra_arrets_prop {#1/type} \l_ra_arret_type_tl
    % Link destinations are exclusive. Only a verified ECLI can supply the fallback.
    \tl_if_empty:NT \l_ra_arret_url_tl
     {
      \tl_if_empty:NF \l_ra_arret_opendata_tl
       {
        \regex_match:nVTF {\Ahttps?://} \l_ra_arret_opendata_tl
         {\tl_set_eq:NN \l_ra_arret_url_tl \l_ra_arret_opendata_tl}
         {
           \tl_set:Nx \l_ra_arret_url_tl
             {https\char_generate:nn {58}{12}//opendata.justice-administrative.fr/recherche/shareFile/\l_ra_arret_opendata_tl}
         }
       }
     }
    \tl_if_empty:NT \l_ra_arret_url_tl
     {
       \tl_if_empty:NF \l_ra_arret_id_tl
        {
          \tl_set:Nx \l_ra_arret_url_tl
            {https\char_generate:nn {58}{12}//www.legifrance.gouv.fr/\l_ra_arret_fonds_tl/id/\l_ra_arret_id_tl}
        }
     }
    \tl_if_empty:NT \l_ra_arret_url_tl
     {
       \str_if_eq:VnT \l_ra_arret_type_tl {ue}
        {
          \tl_if_empty:NF \l_ra_arret_ecli_tl
           {
             \tl_set:Nx \l_ra_arret_url_tl
               {https\char_generate:nn {58}{12}//eur-lex.europa.eu/legal-content/FR/TXT/?uri=ecli\char_generate:nn {58}{12}\l_ra_arret_ecli_tl}
           }
        }
     }
    \prop_gput:NnV \g_ra_arrets_prop {#1/url} \l_ra_arret_url_tl
   }
 }
\NewDocumentCommand{\DeclarerArret}{s}
 {\IfBooleanTF{#1}{\ra_gol_case:nn}{\ra_named_case:}}
\cs_new_protected:Npn \ra_gol_case:nn #1#2
 {
  \ra@check{\A ((CETATEXT|JURITEXT)[0-9]{12}|TA[0-9]{2,3}-(DTA|ORTA)-[0-9]{7}-[0-9]{8})\Z}{#1}\ra@required{#2}
  \ra_case_known:nT {#1}
    {\ClassError{recoursadmin}{Duplicate~case}{Use~a~unique~key.}}
  \prop_put:Nnn \g_ra_arrets_prop {#1/label}{#2}
  \regex_match:nnTF {\A TA} {#1}
   {\ra_gol_tribunal:w #1\q_stop}
   {\regex_match:nnTF {\A CETATEXT} {#1}
     {\prop_put:Nnn \g_ra_arrets_prop {#1/url}{https\c_colon_str //www.legifrance.gouv.fr/ceta/id/#1}}
     {\prop_put:Nnn \g_ra_arrets_prop {#1/url}{https\c_colon_str //www.legifrance.gouv.fr/juri/id/#1}}}
 }
\cs_new_protected:Npn \ra_gol_tribunal:w #1-#2-#3-#4\q_stop
 {
  \prop_put:Nnx \g_ra_arrets_prop {#1-#2-#3-#4/url}
   {https\c_colon_str //opendata.justice-administrative.fr/recherche/shareFile/#1/#2\c_underscore_str #3\c_underscore_str #4}
 }
\NewDocumentCommand{\ra_named_case:}{mmmm O{}}
 {\ra_arret_enregistrer:nnnnn {#1}{#2}{#3}{#4}{#5}}
\cs_new:Npn \ra_arret_valeur:nn #1#2
 {\prop_item:Nn \g_ra_arrets_prop {#1/#2}}
\cs_new_protected:Npn \ra_arret_reference:nn #1#2
 {
  \prop_if_in:NnTF \g_ra_arrets_prop {#1/label}
    {{\color{LienJurisprudence}\ra_arret_lien:nnn {#1}{\ra_arret_valeur:nn {#1}{label}}{#2}}}
    {\ra_named_reference:nn {#1}{#2}}
 }
\cs_new_protected:Npn \ra_named_reference:nn #1#2
 {
  \ra_arret_valeur:nn {#1}{juridiction},~
  \ra_arret_valeur:nn {#1}{date},~
  \prop_get:NnN \g_ra_arrets_prop {#1/titre} \l_ra_arret_titre_tl
  \tl_if_empty:NF \l_ra_arret_titre_tl
    {\emph{\tl_use:N \l_ra_arret_titre_tl},~}
  \prop_get:NnN \g_ra_arrets_prop {#1/type} \l_ra_arret_type_tl
  \str_if_eq:VnTF \l_ra_arret_type_tl {ue}{aff.~}{\no~}
  \ra_arret_lien:nnn {#1}{\ra_arret_valeur:nn {#1}{numero}}{#2}
 }
\cs_new_protected:Npn \ra_arret_lien:nnn #1#2#3
 {
  \tl_set:Nx \l_ra_arret_destination_tl {\ra_arret_valeur:nn {#1}{url}}
  \bool_if:nTF {#3 && \g_ra_arrets_liens_bool}
   {
    \tl_if_empty:NTF \l_ra_arret_destination_tl
     {#2}
     {\exp_args:NV \href \l_ra_arret_destination_tl {#2}}
   }
   {#2}
 }
\cs_new_protected:Npn \ra_arret_afficher:nnnn #1#2#3#4
 {
  \ra_case_known:nTF {#1}
   {
    \str_if_eq:nnT {#4}{parenthese} {\textup{(}}
    \ra_arret_reference:nn {#1}{#3}
    \tl_if_blank:nF {#2} {,~#2}
    \str_if_eq:nnT {#4}{parenthese} {\textup{)}}
   }
   {\ClassError{recoursadmin}{Arret~`#1'~non~declare}{Ajouter~sa~reference~dans~jurisprudence.tex.}}
 }
\NewDocumentCommand{\Arret}{s O{} m}
 {\IfBooleanTF{#1}{\ra_arret_afficher:nnnn {#3}{#2}{\c_false_bool}{hors}}{\ra_arret_afficher:nnnn {#3}{#2}{\c_true_bool}{hors}}}
\NewDocumentCommand{\ArretParenthese}{s O{} m}
 {\IfBooleanTF{#1}{\ra_arret_afficher:nnnn {#3}{#2}{\c_false_bool}{parenthese}}{\ra_arret_afficher:nnnn {#3}{#2}{\c_true_bool}{parenthese}}}
\NewDocumentCommand{\FicheArret}{m}
 {\ra_arret_afficher:nnnn {#1}{}{\c_true_bool}{hors}%
  \prop_get:NnN \g_ra_arrets_prop {#1/type} \l_ra_arret_type_tl
  \str_if_eq:VnF \l_ra_arret_type_tl {ue}
   {\prop_get:NnNT \g_ra_arrets_prop {#1/ecli} \l_ra_arret_ecli_tl
     {\tl_if_empty:NF \l_ra_arret_ecli_tl
       {\space (ECLI :~{\NoAutoSpacing\tl_use:N \l_ra_arret_ecli_tl})}}}}
\ExplSyntaxOff
\makeatother
\endinput
