# Referencia externa del ajuste global en PLS-SEM (cSEM, modelo de compuestos): SRMR y d_ULS del modelo saturado
# (los constructos se correlacionan libremente) y del modelo estimado (las correlaciones entre constructos son las
# que implican las rutas). Dos modelos: mediación parcial (saturado = estimado) y mediación total (difieren).
#   Rscript validar_ajuste_pls.R <encuesta_demo.csv> <salida.csv>
suppressPackageStartupMessages(library(cSEM))
args <- commandArgs(trailingOnly = TRUE)
d <- read.csv(args[1])
cols <- c("cli1", "cli2", "cli3", "com1", "com2", "com3", "des1", "des2", "des3", "satisfaccion")
d <- d[complete.cases(d[, cols]), cols]
medicion <- "
  clima <~ cli1 + cli2 + cli3
  compromiso <~ com1 + com2 + com3
  desempeno <~ des1 + des2 + des3
"
modelos <- list(
  parcial = paste(medicion, "compromiso ~ clima\n desempeno ~ clima + compromiso"),
  total = paste(medicion, "compromiso ~ clima\n desempeno ~ compromiso"),
  cuatro = paste(medicion, "sat <~ satisfaccion\n compromiso ~ clima\n desempeno ~ compromiso\n sat ~ clima + desempeno")
)
filas <- list()
for (n in names(modelos)) {
  res <- csem(.data = d, .model = modelos[[n]], .PLS_modes = "modeA", .PLS_weight_scheme_inner = "path")
  for (sat in c(TRUE, FALSE)) {
    caso <- ifelse(sat, "saturado", "estimado")
    filas[[length(filas) + 1]] <- data.frame(modelo = n, caso = caso, que = "srmr", valor = calculateSRMR(res, .saturated = sat))
    filas[[length(filas) + 1]] <- data.frame(modelo = n, caso = caso, que = "d_uls", valor = calculateDL(res, .saturated = sat))
  }
}
write.csv(do.call(rbind, filas), args[2], row.names = FALSE)
print(do.call(rbind, filas))
