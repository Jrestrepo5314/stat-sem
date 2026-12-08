# Referencia externa de los índices de modificación y de la estimación robusta (Satorra-Bentler) en el
# SEM por covarianzas: lavaan. Escribe en formato largo (modelo, tipo, a, b, valor).
#   Rscript validar_mi_robusto.R <encuesta_demo.csv> <salida.csv>
suppressPackageStartupMessages(library(lavaan))
args <- commandArgs(trailingOnly = TRUE)
d <- read.csv(args[1])
filas <- list()
poner <- function(modelo, tipo, a, b, valor) {
  filas[[length(filas) + 1]] <<- data.frame(modelo = modelo, tipo = tipo, a = a, b = b, valor = as.numeric(valor))
}
volcar <- function(nombre, sintaxis, datos) {
  f <- sem(sintaxis, data = datos, estimator = "ML")
  mi <- modindices(f)
  for (i in seq_len(nrow(mi))) {
    par <- paste(mi$lhs[i], mi$op[i], mi$rhs[i])
    poner(nombre, "mi", par, "", mi$mi[i]); poner(nombre, "epc", par, "", mi$epc[i]); poner(nombre, "sepc", par, "", mi$sepc.all[i])
  }
  pe <- parameterEstimates(f)
  for (i in seq_len(nrow(pe))) poner(nombre, "ee_ml", paste(pe$lhs[i], pe$op[i], pe$rhs[i]), "", pe$se[i])
  r <- sem(sintaxis, data = datos, estimator = "MLM")
  pe <- parameterEstimates(r)
  for (i in seq_len(nrow(pe))) poner(nombre, "ee_robusto", paste(pe$lhs[i], pe$op[i], pe$rhs[i]), "", pe$se[i])
  m <- fitMeasures(r, c("chisq", "df", "chisq.scaled", "chisq.scaling.factor", "pvalue.scaled", "baseline.chisq", "baseline.df",
                        "baseline.chisq.scaled", "baseline.chisq.scaling.factor", "cfi.scaled", "tli.scaled", "rmsea.scaled",
                        "cfi.robust", "tli.robust", "rmsea.robust"))
  for (k in names(m)) poner(nombre, "ajuste", k, "", m[[k]])
}

MED <- "
  clima =~ cli1 + cli2 + cli3
  compromiso =~ com1 + com2 + com3
  desempeno =~ des1 + des2 + des3
"
volcar("mediacion", paste0(MED, "compromiso ~ clima\ndesempeno ~ compromiso"), d)
volcar("afc", MED, d)
# con una variable observada exógena (lavaan la deja fija en sus valores muestrales, como semopy)
volcar("exogena", paste0(MED, "compromiso ~ clima\ndesempeno ~ clima + compromiso + antiguedad"), d[complete.cases(d$antiguedad), ])

write.csv(do.call(rbind, filas), args[2], row.names = FALSE)
cat("listo:", length(filas), "valores\n")
