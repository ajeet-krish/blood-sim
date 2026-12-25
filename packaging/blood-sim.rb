class BloodSim < Formula
  desc "Agent-first pure-Blood FEA, CFD, and meshing simulation suite"
  homepage "https://github.com/anomalyco/blood-sim"
  version "0.6.0"
  license "MIT"

  depends_on "python@3.12" => :recommended

  def install
    bin.install "build/crucible"
    bin.install "build/bloodcfd"
    bin.install "build/anvil"
    bin.install "build/blood-sim"
    bin.install "build/blood_gpu_lbm_metal" if File.exist?("build/blood_gpu_lbm_metal")
    pkgshare.install "build/lbm_d3q19.metallib" if File.exist?("build/lbm_d3q19.metallib")
    pkgshare.install "packaging/mcp_servers.json"
  end

  test do
    assert_match "crucible", shell_output("#{bin}/crucible version")
    assert_match "bloodcfd", shell_output("#{bin}/bloodcfd version")
    assert_match "anvil", shell_output("#{bin}/anvil version")
  end
end
