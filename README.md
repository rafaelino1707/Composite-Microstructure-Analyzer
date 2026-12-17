# CMA | Composite Microstructure Analyzer v1.1

Ferramenta desktop de estereologia 2D desenvolvida para o TP de MPFA (FEUP). Interface técnica clássica em inglês; documentação em português. Não é uma aplicação certificada nem um algoritmo de identificação química.

## Executar (Windows)
1. Extrair o ZIP integralmente. Instalar Python 3.11 ou 3.12 (com Tcl/Tk; opção padrão).
2. Abrir `start_windows.bat`. A primeira execução precisa de internet para instalar dependências.
3. Alternativa no PowerShell, na pasta CMA:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Linux: `python3-tk` pode ser necessário; executar `bash start_linux.sh`. O código também funciona sem GUI via `batch.py`.

## Procedimento de análise
1. Abrir uma imagem ou escolher uma das 11 incluídas. Os presets para os nomes conhecidos são **sugestões exploratórias**, não medições validadas. Não usar os presets em imagens diferentes com o mesmo nome.
2. A calibração automática inicia-se ao abrir uma imagem. O detector procura no canto inferior direito uma caixa branca com contorno escuro, mede os extremos da linha interna no sistema de coordenadas da imagem original e compara o texto com cinco modelos de caracteres da anotação Olympus (10, 20, 50, 100 e 200 µm). A divisão do comprimento nominal pelo comprimento em píxeis fornece µm/px. A caixa identificada é assinalada a verde-azulado. O nome do ficheiro não determina a escala. Se o texto for ambíguo, o comprimento em píxeis continua disponível, mas o valor em µm fica vazio; introduzi-lo manualmente. Se a caixa não for encontrada, usar `Calibrate: click 2 endpoints` (extremidades da barra interior). A deteção não é OCR universal: formatos diferentes, unidades diferentes, anotações muito comprimidas ou outras escalas requerem verificação/manual. Assinalar `Calibration verified` apenas depois de confirmar visualmente. Os campos são editáveis; qualquer edição exige nova validação. `Detect scale bar automatically` permite repetir a deteção.
3. `Select ROI`: arrastar uma região retangular de interesse. A ROI sugerida e o botão `Full usable field` excluem a caixa de escala identificada; não é permitida uma análise com uma ROI que a intersecte. Excluir barra, resina de montagem, bordos externos e zonas desfocadas. Para uma média global, escolher regiões de forma sistemática/aleatória e representativa, incluindo as zonas ricas em resina; não selecionar só aglomerados de fibras. Registar o critério.
4. `Transverse`: para secções de fibras aproximadamente circulares, incluindo matriz dentro da região. `Mixed / architecture`: para imagens com fibras longitudinais e transversais; desativa medições de diâmetro/centróides. A área é estimada em ambos os modos. `Measure distance` permite medir manualmente a espessura das camadas com dois pontos.
5. Otsu é o ponto inicial. `Threshold offset` positivo aumenta o limiar e reduz a área de fase clara. Ajustar em passos de 0.01; comparar com o original. Adaptive usa média gaussiana local, não é necessariamente superior. A correção de iluminação pode alterar o contraste: ativar apenas se necessário. Ajustar a escala de fundo para ser maior que as fibras. `Min. object` remove pequenas componentes em µm². O diâmetro esperado controla a separação de objetos e o filtro geométrico, não é um resultado medido.
6. `RUN ANALYSIS`. A análise corre num processo separado da interface. É possível selecionar outra micrografia durante o cálculo ou exportação; o resultado antigo é descartado se a imagem ou os parâmetros mudarem. O novo cálculo pode iniciar assim que terminar a tarefa anterior. A pré-visualização não invoca LaTeX, evitando bloqueios de composição tipográfica. Em `Result view` inspecionar original, máscara, contorno, fibras individuais, mapa local, foco, Voronoi, histogramas, convergência, sensibilidade e perfil. Depois de alterar parâmetros, executar novamente; a exportação guarda os parâmetros usados na última execução.
7. `EXPORT CSV / PNG / SVG` cria uma pasta com JSON de parâmetros, CSV, máscara e gráficos. O registo inclui o método de calibração, valor em µm, comprimento em píxeis, estado de verificação e, quando detetados, caixa e similaridade do texto (não é uma probabilidade). A exportação usa Palatino/newpx quando o LaTeX local está funcional, com fallback para tipografia serif nativa. Para forçar exportação sem LaTeX, definir `CMA_EXPORT_TEX=0`. Os eixos em µm têm origem no canto superior esquerdo da ROI. `roi` guarda as coordenadas na imagem original. Usar CSV no PGFPlots ou SVG/PNG para gráficos. Para exportar a imagem vetorial em PDF usar Inkscape ou Matplotlib.

## Atualização 1.1
Para atualizar uma instalação existente, substituir `app.py`, `plots.py`, `batch.py` e `presets.py`, e adicionar `calibration.py`, `scale_templates.npz` e `jobs.py` na mesma pasta. Não é necessário instalar OCR. As dependências existentes mantêm-se. Conservar uma cópia dos ficheiros anteriores se foram feitos ajustes locais.

## Modelo e limites
- Área: Af/A, por contagem dos pixels da máscara. Linha: razão ponderada dos comprimentos de interseção de linhas horizontais e verticais sorteadas com reposição. Pontos: amostragem uniforme aleatória com reposição. Os três estimadores partilham a mesma segmentação, pelo que a concordância não prova validade física. O resultado é fração areal da ROI; apenas uma amostragem representativa permite interpretá-lo como estimativa de fração volúmica (princípio de Delesse).
- A máscara tem duas fases, fibra candidata e não-fibra; não separa matriz de vazios. O programa não identifica carbono/vidro/epóxido nem confirma porosidade, fissuras ou sequência de empilhamento. A interpretação permanece humana. O perfil horizontal é uma ferramenta auxiliar, não uma deteção automática de camadas.
- Watershed sobre a transformada de distância e máximos locais. Área, diâmetro equivalente, eixos, circularidade (perímetro de Crofton), excentricidade. O filtro exclui objetos cortados pela borda, diâmetro fora de 0.45–1.65 vezes o esperado, excentricidade > 0.88 ou circularidade < 0.45. Esses critérios podem enviesar a distribuição. Objetos rejeitados continuam a contribuir para a fração areal. A inspeção de contornos é obrigatória.
- Distâncias do 1.º e 2.º vizinhos e Voronoi calculados entre centros de objetos aceites. Células infinitas e células que cruzam o bordo da ROI não recebem área. As distâncias sofrem efeitos de bordo e de deteções omitidas. Não são estimativas não enviesadas da distribuição global.
- Mapa de concentração local: média móvel em janela quadrada de tamanho físico configurável; junto aos bordos usa a parte disponível da janela. A escala de cores é fixa 0–100%. Mapa de foco: energia laplaciana relativa, não classificador automático; depende também do conteúdo microestrutural.
- Convergência: distribuição de frações de janelas quadradas de diferentes tamanhos amostradas uniformemente dentro da ROI; quantis 5–95% não são intervalos de confiança da média, janelas sobrepostas não independentes. Sensibilidade: varredura de ±0.06 do offset de intensidade (normalizado 0–1), não incerteza total.
- As micrografias podem sobrepor-se. Não juntar as 11 como se fossem observações independentes. As imagens fornecidas aqui são WebP de 1920 × 1440; preferir originais JPG/TIFF sem recompressão adicional para os resultados finais. Validar manualmente em várias ROIs e comparar com ImageJ/Fiji.

## Batch e testes
`python batch.py --plots` analisa as imagens conhecidas usando ROIs exploratórias e deteção automática da escala e exporta `results_batch/image_summary.csv`; não calcula uma média global. `python -m unittest discover -s tests -v` verifica a deteção em discos sintéticos de diâmetro conhecido, a consistência de área/linha/pontos, os 11 ficheiros e a rejeição de calibração inválida, a deteção da escala nas imagens originais e modificadas, e a rejeição de resultados de um trabalho anterior após mudar de imagem.

`examples/050x_06/` contém uma execução anterior (v1.0), não validada, com a máscara, CSV e figuras exportadas. Os resultados não devem ser citados como definitivos.

## Referências de partida (fornecidas pelo professor)
- Carlsson et al., Experimental characterization of advanced composite materials (métodos da área e da linha).
- Vaughan & McCarthy (2010), A combined experimental–numerical approach for generating statistically equivalent fibre distributions for high strength laminated composite materials, Composites Science and Technology 70, 291–297 (estatística espacial).
- Slides TP_polimento, MPFA, 26/10/2026.
